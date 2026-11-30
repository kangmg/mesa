import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("download_papers", Path(__file__).resolve().parents[1] / "scripts/download_papers.py")
downloader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(downloader)
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF\n"


class Handler(BaseHTTPRequestHandler):
    calls = []

    def do_GET(self):
        self.calls.append(self.path)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(PDF if self.path == "/paper.pdf" else
                         b'<meta name="citation_pdf_url" content="/paper.pdf">' if self.path == "/landing" else b"Access denied")

    def log_message(self, *args):
        pass


class DownloadTest(unittest.TestCase):
    def test_landing_pdf_resume_and_failure(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                url = f"http://127.0.0.1:{server.server_port}"
                item = {"title": "Paper", "url": url + "/landing", "section": "computational_proof_strategy"}
                result = downloader.download_one(item, root)
                self.assertEqual(result["status"], "available")
                self.assertEqual(Path(result["path"]).read_bytes(), PDF)
                count = len(Handler.calls)
                self.assertTrue(downloader.download_one(item, root)["reused"])
                self.assertEqual(len(Handler.calls), count)
                failure = downloader.download_one(dict(item, url=url + "/denied"), root)
                self.assertEqual(failure["status"], "unavailable")
                self.assertEqual(len(list(root.rglob("*.pdf"))), 1)
                source = root / "search.json"
                source.write_text(json.dumps({"sections": {"computational_proof_strategy": [item],
                                                          "domain_foundation": [dict(item, section="domain_foundation", url=url + "/denied")]}}))
                self.assertEqual(downloader.main(["--input", str(source), "--outdir", str(root)]), 0)
                report = json.loads((root / "download_results.json").read_text())
                self.assertEqual((report["available"], report["unavailable"]), (1, 1))
        finally:
            server.shutdown()
            server.server_close()
            worker.join()

    def test_section_dedup_and_invalid_pdf(self):
        item = {"title": "Paper", "doi": "10.1/example"}
        result = downloader.records({"sections": {"domain_foundation": [item, item]}})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["section"], "domain_foundation")
        self.assertFalse(downloader.is_pdf(b"%PDF-1.4 truncated"))
        self.assertFalse(downloader.is_pdf(b"<html>error</html>"))

    def test_cross_section_download_once_and_resume(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                item = {"title": "Paper", "doi": "10.1/shared", "pdf_url": f"http://127.0.0.1:{server.server_port}/paper.pdf"}
                source = root / "search.json"
                alias = dict(item, doi="https://doi.org/10.1/SHARED")
                source.write_text(json.dumps({"sections": {"domain_foundation": [item], "legacy_anchor": [alias]}}))
                count = len(Handler.calls)
                self.assertEqual(downloader.main(["--input", str(source), "--outdir", str(root)]), 0)
                self.assertEqual(len(Handler.calls) - count, 1)
                report = json.loads((root / "download_results.json").read_text())
                self.assertEqual(report["available"], 1)
                self.assertEqual(report["papers"][0]["sections"], ["domain_foundation", "legacy_anchor"])
                self.assertEqual(len(list(root.rglob("*.pdf"))), 1)
                original = report["papers"][0]["path"]
                reused = downloader.download_one(dict(item, section="legacy_anchor"), root)
                self.assertEqual(reused["path"], original)
                self.assertTrue(reused["reused"])
                self.assertEqual(len(Handler.calls) - count, 1)
                source.write_text(json.dumps({"sections": {"legacy_anchor": [alias], "domain_foundation": [item]}}))
                self.assertEqual(downloader.main(["--input", str(source), "--outdir", str(root)]), 0)
                self.assertEqual(len(Handler.calls) - count, 1)
                self.assertEqual(len(list(root.rglob("*.pdf"))), 1)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()

    def test_url_path_case_is_not_folded(self):
        self.assertNotEqual(downloader.paper_identity({"url": "https://example.org/A.pdf"}),
                            downloader.paper_identity({"url": "https://example.org/a.pdf"}))
        papers = [{"title": "Paper", "url": f"https://example.org/{name}.pdf"} for name in ("A", "a")]
        self.assertEqual(len(downloader.records({"papers": papers})), 2)


if __name__ == "__main__":
    unittest.main()
