<p align="center">
  <img src="assets/mesa-hero.png" alt="MESA computational chemistry agent overview" width="78%">
</p>

<h1 align="center">MESA: Lightweight MLIP Research Agent</h1>

<p align="center">
  A Codex-native research agent for computational chemistry, designed to carry
  an investigation from literature understanding and hypothesis generation to
  UMA/MLIP calculations, evidence validation, and optional manuscript writing.
</p>

---

MESA is an end-to-end agent for catalyst discovery and mechanistic analysis.
It connects literature understanding, atomistic modeling, calculation planning,
result analysis, figure generation, and paper drafting into one agent-driven loop.

New recipe trees use `P001/C001/E001`; shared E units live once at the recipe
root, and C manifests live directly in C folders. Historical indexed paths
remain readable without moving results. Independent tasks use fresh workers
across stages/strategies. Adsorption defaults to at most four candidates per
slab/adsorbate selected from literature/search, with no separate selection reports.

In practice, MESA is meant to move from a research question to a
publication-ready quality computational chemistry manuscript, with every claim
grounded in explicit calculations and reviewable evidence.

Our direction is simple: build an agent that can do research better than a PhD
student. That is what we are working toward.

## Fresh Clone Setup

Clone the repository, then expose only the initialization skill to Codex:

```bash
git clone https://github.com/GuGroup/mesa.git
cd mesa
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
ln -sfn "$PWD/SKILL/init/initialize-mesa" \
  "${CODEX_HOME:-$HOME/.codex}/skills/initialize-mesa"
```

Then open Codex in this checkout and use `initialize-mesa` for needed setup.
Its project-initialization operation records project identity and sources. An authorized research
request continues directly; setup-only requests stop after setup.

This lightweight checkout executes UMA/MLIP only. Literature download is
automatic. Recipes and dependency plans use a single resumable entry point,
batched LLM classification, and a project-local response cache. Independent E
work may run concurrently within compute limits; E/C/P provenance is retained.
Manuscripts are optional deliverables, and duplicate reports and prompt dumps
are opt-in. Historical `project/` outputs are preserved.

See [workflow.md](workflow.md) for the active contract. There are 35 discoverable
skills; [SKILL/aliases.json](SKILL/aliases.json) maps former operations to their
owners. VASP-only analysis/submission skill modules have been retired. Historical
project outputs remain untouched. Source/output targets are tracked with
`tools/refactor_metrics.py`; source relocation does not count as reduction.

## Refactor verification

Evidence/manuscript B connects canonical search JSON to download and citation
consumers; unchanged PDF/search/registry/parser fingerprints reuse the existing
citation library. The duplicate skill-local legacy downloader resolver is retired.
`prepare_figures.py` composes mapping, realization and captions in memory into
one `figure_bundle.json`, read directly by Results collection and DOCX insertion.
Exact model/prompt matches reuse figure intents while remapping current evidence;
existing PNGs remain at their source paths instead of being copied. A bounded
old/new fixture retains one file instead of four with unchanged captions and image
bytes; it is not a full-workflow output benchmark.
All six DOCX polish operations now share in-memory XML transforms, one package
read and atomic publication. Stage subprocesses and intermediate configs/reports/
documents are gone; standalone reports are opt-in. Archived six-stage results
match canonical document XML and unchanged non-document package bytes. Namespace
prefixes are standardized, not a claim of byte-identical document XML.
198 offline tests pass. No paid requests, live publisher-download tests or visual
Word rendering were performed. Source-size and full-workflow output targets remain
open. Recovery: `project/mesa_refactor/pre_evidence_manuscript_B_20261010.tar.gz`.
Historical outputs and the original strategy-generation prompt are unchanged.

Research-core A removes slabuilder's unused second placement/weighted-alpha/
structure-proposal stack, retaining bulk/slab/gas construction and validation.
Dedicated geometric, Windows MJS and AdsorbDiff routes are unchanged; retired
APIs are not aliases to different scientific methods. OER/NO3RR share input and
CLI plumbing; HER shares evidence/table utilities. E dispatch/record share one
dependency check and aggregation reads each E chain once per operation.
The 193-test offline suite passes, including 36 complete old/new correction
result comparisons and active gas/slab construction checks. Missing correction
test inputs were replaced with explicitly synthetic fixtures, not research data.
Retained model functions match the archived AST; the strategy prompt is protected.
Recovery: `project/mesa_refactor/pre_research_core_A_20261010.tar.gz` (including
retired API tests). Historical research outputs are untouched. This does not
validate GPU weights, native Windows execution or every molecular alias:
the pre-existing HNO3 default-builder failure remains unresolved.

Endpoint/manuscript/modeling cleanup retains one analysis JSON with embedded
metrics and one optional batch readiness JSON. Endpoint rendering and explicit
visual review are opt-in; reviews cannot upgrade a numerical failure. UMA limits
come from actual result settings. Missing forces fail and incomplete geometry
checks warn; clean steps-only continuation does not require an LLM review.
Manuscript writers share context/paragraph plumbing and DOCX insertion shares
Word namespace handling. Duplicate writer/collector Markdown and insertion
Markdown-report exporters are retired; scientific prompts remain unchanged.
Weighted-alpha new/legacy command semantics remain distinct but use one runner;
site JSON and staged POSCAR replace CSV/XYZ/HTML mirrors (fixture: five to two files).
Native Windows engine and GPU/model-weight execution are not covered by these
offline checks. Recovery: `project/mesa_refactor/pre_endpoint_manuscript_modeling_20261010.tar.gz`.

Cross-skill cleanup removes AdsorbDiff's controller/submission/GemNet postprocessing
stack; candidate generation and direct diffusion sampling remain, followed by
recipe-backed UMA relaxation. Strategy generation/revision share validation;
generation retains its restored original prompt and schema,
and queue selection no longer needs separate status ledgers. Energy evaluation
does not scrape experimental prose or subtract untyped experimental quantities;
use the existing evidence-audited quantitative comparison operation instead.
Alkaline HER retains one complete bookkeeping JSON instead of six files; SI
retains one inserter-ready bundle instead of seven. Consumers read those bundles.
Recovery sources: `project/mesa_refactor/pre_cross_skill_cleanup_20261010.tar.gz`.
No historical project outputs or installed scientific engines were removed.

The frozen baseline is `project/mesa_refactor/baseline.json`, inventoried from
the previous `mesa_cu` checkout. Run:

```bash
python3 tools/refactor_metrics.py --baseline project/mesa_refactor/baseline.json
python3 -m unittest discover -s tests -v
```

The skill-count target is reached (70 to 35). Source-size and end-to-end output
targets remain open: merged operations still retain substantial engine code.
The DOCX three-stage regression fixture retains one output instead of six,
with identical document package contents; this is not a full-workflow benchmark.
The E/C/P recorder checks dependencies, immutable attempts and provenance links.
No paid LLM requests or GPU calculations are needed for these regression tests.

Quantitative comparisons accept validated v1/v2 inputs and emit the v2 contract.
Reusing provided literature does not require a new search or unrelated
experimental alignment. Explicit acquisition linkage remains checked.
Results/Introduction collectors retain one digest instead of three files.
Comparison assembly retains an audit matrix plus one writer handoff instead
of six files when enriching Results; --debug restores legacy diagnostics.
Tests cover missing evidence, incompatible pairs, debug equivalence and the
enriched-digest-to-writer handoff without paid API calls.
Removed skill definitions and retired VASP skill sources can be recovered from
`project/mesa_refactor/pre_merge_sources.tar.gz`; historical research outputs
were not deleted.

The unused VASP runtime source was also retired; its verified recovery archive
is `project/mesa_refactor/retired_vasp_runtime_20261010.tar.gz`.
Title/abstract/keywords/conclusion now share one inserter-ready JSON bundle;
the section inserter fills all four targets in memory and saves one DOCX.
Per-section JSON and insertion reports are explicit compatibility/debug exports.

UMA relaxation/vibration use one local entry point:
`SKILL/calculation/relax-uma-trajectory/scripts/uma.py`.
The old controllers, runners, qsub wrappers and duplicate configuration/envelope
files are retired. Settings are embedded in numerical results; retry decisions
use stdout/stdin rather than another config file. The recovery archive is
`project/mesa_refactor/pre_uma_unification_20261010.tar.gz`.
The five UMA Python modules (1,810 lines) are replaced by one 176-line script.
Relaxation retains three files; vibration retains two, including all raw
displacement forces in one cache. Both default to oc20. Methods collection reads
actual settings from these results, without requiring another batch report.
Grid rendering/cropping/padding now
stays in memory unless a persistent cache is explicitly requested. The historical
Re slab three-view regression retains one figure instead of ten files, with
identical RGBA pixels. UMA regression checks use an explicitly labeled test
potential, including archived-runner numerical equivalence, nonconvergence,
constraints, cell relaxation, imaginary modes and combined displacement forces.
These are not GPU/model-weight validation. Run
`tests/test_project_regression.py` with the modeling Python; these comparisons
skip when the historical input or sibling `mesa_cu` checkout is unavailable.

Manuscript cleanup now retains original figure-source references, JSON handoffs
and final exports without copied/sanitized source trees or duplicate QA Markdown.
Caption polishing requires `--polish`; deterministic captions make no API call.
Citation selection embeds its full audit in the cited-section JSON. The source
library's BibTeX export and insertion reports are opt-in. Citation conversion
uses temporary Markdown/CSL/BibTeX/DOCX files and publishes one validated DOCX.
Introduction, Results and Methods share one execution implementation.

The historical S4 figure/caption/DOCX fixture (with an explicitly reused existing
energy-diagram PNG) retains 7 files instead of 69, preserving document XML and
embedded image bytes. This is a bounded fixture, not a full research-loop
measurement. The pre-cleanup manuscript sources are recoverable from
`project/mesa_refactor/pre_manuscript_cleanup_20261010.tar.gz`; research artifacts
were not removed.

Core cleanup keeps the public CHON balancing API but replaces its nine-module
policy/wrapper/serializer stack with one implementation. Import no longer runs
a demo. Empty pathway states/components now fail instead of being silently
discarded. Two hundred seeded pathways match the previous metadata and conserve
CHON counts. Unused weighted-alpha demo/report helpers and the analyzer's
duplicate Markdown review have been removed; numerical diagnosis and topology
algorithms are retained. Bulk/slab/balancing instructions and repeated cross-skill
boilerplate are shortened without duplicating them in new reference files.
Recovery sources: `project/mesa_refactor/pre_core_cleanup_20261010.tar.gz`.

Closure cleanup removes the unused initialization profile/status/runtime-plan
artifact lifecycle. Runtime list/check/install/smoke/bootstrap remain available;
local UMA no longer requires qsub. Recovery sources are in
`project/mesa_refactor/pre_closure_C_20261011.tar.gz`.
The uncalled legacy VASP energy-diagram implementation (including import-time
personal paths and its obsolete tests) is archived separately in
`project/mesa_refactor/retired_energy_diagram_C_20261011.tar.gz`.
Neither installed environments nor historical research results were removed.

Run `python tools/verify_refactor.py` with a modeling interpreter containing
ASE, NumPy, the modeling dependencies and pytest. This discovers owned unittest
and pytest suites, checks Python syntax, and prints results without report files.
Skipped tests return exit code 2 rather than a complete pass; failures return 1.
Tests cover runtime ownership, immutable failure/restart/retry aggregation,
historical fixtures, numerical comparisons and bounded manuscript pipelines.
They do not validate an entire live research loop, real UMA GPU/model weights,
publisher access, or the end-to-end output-file target. The HNO3 gas-construction
failure remains unresolved. The protected strategy-generation prompt is unchanged.
