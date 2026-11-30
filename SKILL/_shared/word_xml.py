"""Word namespace compatibility shared by section and citation insertion."""
from xml.etree import ElementTree as ET

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
    "w16se": "http://schemas.microsoft.com/office/word/2015/wordml/symex",
    "w16cid": "http://schemas.microsoft.com/office/word/2016/wordml/cid",
    "w16": "http://schemas.microsoft.com/office/word/2018/wordml",
    "w16cex": "http://schemas.microsoft.com/office/word/2018/wordml/cex",
    "w16sdtdh": "http://schemas.microsoft.com/office/word/2020/wordml/sdtdatahash",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "wp14": "http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "v": "urn:schemas-microsoft-com:vml",
    "o": "urn:schemas-microsoft-com:office:office",
    "w10": "urn:schemas-microsoft-com:office:word",
}

for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)

def qn(prefix: str, tag: str) -> str:
    return f"{{{NS[prefix]}}}{tag}"

def used_namespace_uris(root: ET.Element) -> set[str]:
    uris: set[str] = set()
    for node in root.iter():
        if node.tag.startswith("{"):
            uris.add(node.tag[1:].split("}", 1)[0])
        for attr in node.attrib:
            if attr.startswith("{"):
                uris.add(attr[1:].split("}", 1)[0])
    return uris

def normalize_mc_ignorable(root: ET.Element) -> None:
    ignorable_attr = qn("mc", "Ignorable")
    used = used_namespace_uris(root)
    preferred = ["w14", "w15", "w16se", "w16cid", "w16", "w16cex", "w16sdtdh", "wp14"]
    active = [prefix for prefix in preferred if NS.get(prefix) in used]
    if active:
        root.set(ignorable_attr, " ".join(active))
    elif ignorable_attr in root.attrib:
        del root.attrib[ignorable_attr]
