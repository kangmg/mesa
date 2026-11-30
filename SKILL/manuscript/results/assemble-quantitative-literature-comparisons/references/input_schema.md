# Comparison Input Schema, Version 2

The assembler requires one domain-neutral JSON object. All scientific semantics
come from the project; the reusable script contains no reaction, material,
property, method, reference-electrode, or favorable-direction catalog.

## Top-level object

```json
{
  "schema_version": 2,
  "experimental_input": {},
  "experimental_alignment": [],
  "literature_search": {},
  "records": [],
  "semantic_aliases": {},
  "unit_conversions": [],
  "metric_policies": []
}
```

The acquisition fields are conditional, not startup gates. Omit experimental
input/alignment when comparing literature only; experimental records still
require linked experimental evidence. Omit literature_search when reusing
provided records: the output records performed=false and does not fabricate a
search. If a search audit is supplied, its source linkage is validated strictly.
Schema-v1 quantitative records are accepted with the same validation; outputs
use v2, including target_record_id and difference_present_minus_target.

## Experimental input

```json
{
  "experimental_input": {
    "source_ref": "controlled project source",
    "citation_key": "optional-primary-source-key",
    "public_date": "YYYY-MM-DD",
    "observations": [
      {
        "id": "input-observation-1",
        "statement": "Evidence-bounded observation",
        "locator": "page, figure, table, dataset row, or equivalent",
        "evidence_type": "quantitative",
        "metric_semantic_id": "project.metric.optional",
        "quantity": {"value": 1.25, "unit": "project-unit"},
        "entity": {},
        "conditions": {}
      }
    ]
  }
}
```

`source_ref`, a non-empty `observations` list, unique observation ids,
`statement`, `locator`, and `evidence_type` are required. `evidence_type` is a
project label, not a controlled domain vocabulary. If `quantity` is supplied,
it follows the quantitative-record rules below.

## Experimental alignment

```json
{
  "experimental_alignment": [
    {
      "id": "alignment-1",
      "input_observation_ids": ["input-observation-1"],
      "present_evidence_refs": ["project evidence locator"],
      "classification": "trend_consistent",
      "statement": "What agrees or does not agree",
      "basis": "Why this classification is justified",
      "limitations": ["Boundary on the claim"]
    }
  ]
}
```

At least one alignment is required. Allowed classifications are `direct`,
`trend_consistent`, `partial`, `contradictory`, and `unsupported`. Observation
ids must resolve to `experimental_input.observations`. Present evidence
references, statement, and basis are required. `partial`, `contradictory`, and
`unsupported` records require at least one limitation.

## Literature-search audit

```json
{
  "literature_search": {
    "performed": true,
    "searched_at": "ISO-8601 timestamp",
    "topic_basis": "Project-derived search boundary",
    "queries": ["actual query string"],
    "cutoff": {
      "mode": "before_input_publication",
      "date": "YYYY-MM-DD",
      "inclusive": false
    },
    "selection_rules": ["Primary sources for quantitative claims"],
    "sources": [
      {
        "citation_key": "PrimarySourceKey",
        "title": "Primary study title",
        "year": 2020,
        "public_date": "YYYY-MM-DD",
        "url": "https://doi.org/...",
        "locator": "abstract, figure, table, page, or equivalent",
        "inclusion_reason": "Why this study is comparable",
        "findings": [
          {
            "statement": "Author-reported finding",
            "metric_semantic_id": "project.metric.optional",
            "quantity": {"value": 2.5, "unit": "project-unit"},
            "conditions": {},
            "comparison_boundary": "What cannot be compared directly"
          }
        ]
      }
    ],
    "excluded_sources": [],
    "no_eligible_sources_reason": "Required only when sources is empty"
  }
}
```

`performed` must be true. Search timestamp, topic basis, at least one query,
cutoff object, and selection rules are required. Each included source must have
a citation key, title, year, authoritative URL or DOI, exact locator, inclusion
reason, and at least one finding with a statement and comparison boundary.
When this audit is supplied, every accepted quantitative `literature` record
must use a citation key present in `literature_search.sources`.

An empty source list is valid only when `no_eligible_sources_reason` is
non-empty. This records a completed negative search instead of fabricating a
comparison.

## Quantitative records

```json
{
  "id": "stable-record-id",
  "source_role": "present_work",
  "status": "accepted",
  "metric": {
    "semantic_id": "project.metric.canonical-id",
    "label": "Public-facing metric label"
  },
  "quantity": {"value": 1.25, "uncertainty": 0.05, "unit": "project-unit"},
  "entity": {"label": "System label", "attributes": {}},
  "conditions": {},
  "reference_basis": {},
  "normalization_basis": {},
  "method": {},
  "provenance": {"source_ref": "project evidence reference"}
}
```

`source_role` is one of:

- `present_work`: requires `provenance.source_ref`;
- `experimental_input`: requires `provenance.source_ref`, `locator`, and an
  `input_observation_id` resolving to the experimental input;
- `literature`: requires `provenance.citation_key` and exact `locator`.

Use either `{"value": 1.25, "unit": "project-unit"}` or
`{"lower": 1.1, "upper": 1.4, "unit": "project-unit"}`. Do not provide both.
Source precision is preserved in audit outputs; public rounding belongs to the
manuscript writer.

## Unit conversions

```json
{"from": "unit-a", "to": "unit-b", "scale": 0.001, "offset": 0.0}
```

The transformation is `to_value = scale * from_value + offset`. The assembler
adds the inverse and may compose paths. Never declare a conversion between
scientifically incompatible reference definitions merely because dimensions
match.

## Metric policies

```json
{
  "semantic_id": "project.metric.canonical-id",
  "canonical_unit": "unit-b",
  "allow_direct": true,
  "comparability_scope_confirmed": true,
  "field_rules": [
    {"path": "reference_basis.definition", "on_difference": "incompatible", "on_missing": "incompatible"},
    {"path": "conditions.temperature", "on_difference": "contextual", "on_missing": "contextual", "numeric_tolerance": 5.0}
  ],
  "operations": ["difference", "ratio", "percent_difference", "range_relation"],
  "directionality": {"mode": "higher_is_favorable"}
}
```

Paths are dot-separated record lookups. `on_difference` and `on_missing` accept
`incompatible`, `contextual`, or `ignore`. Direct comparison requires
`allow_direct: true`, at least one field rule, and
`comparability_scope_confirmed: true`.

Supported operations are `difference`, `ratio`, `percent_difference`, and
`range_relation`. Arithmetic is emitted only for direct pairs. Direction modes
are `higher_is_favorable`, `lower_is_favorable`, `target_is_favorable`, and
`none`; target mode additionally requires `target_value`.

## Classification behavior

A same-metric present/target pair is `incompatible` when units or required bases
conflict, `contextual` when condition differences permit only side-by-side
reporting, and `direct` only when every declared requirement passes.

Experimental alignments complement quantitative pairs by capturing structural
correspondence, ranking agreement, partial agreement, or conflict that cannot
be reduced to same-metric arithmetic.

## Outputs

Default: comparison_matrix.json (including exclusions and acquisition_audit)
plus manuscript_comparison_digest.json. With --results-digest, the second file
is instead results_writer_digest_with_comparisons.json, ready for the Results
writer. Never send the audit matrix as writer evidence. --debug also emits
legacy separate reports, Markdown summary and standalone comparison digest.
Existing historical outputs are not deleted.
