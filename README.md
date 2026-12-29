# evallineage

Membership, lineage and provenance reconciliation for completed
evaluations. Python 3.10 or newer. No runtime dependencies.

This package was renamed from evalledger to evallineage on
2026-12-26 because evalledger is already taken on PyPI by an
unaffiliated package, version 0.1.0, published 2026-12-08.
Installing evalledger from PyPI does not install this code.
See PRIOR_ART.md.

## What it does

A finished evaluation can report success while counting the wrong units.
A retry after a shuffle can select different samples. A resume can copy
rows. A missing unit and an extra unit can cancel out in the row count.
Two scored attempts for one unit can both enter a naive row average.

This package reconciles observed attempt records against an intended
manifest that was fixed before execution. Each intended unit is an
explicit slot, so legitimate repetitions are declared as slots. The
report answers one question: can the evidence establish that every
intended slot contributed exactly once, with matching content, under the
declared scorer, through an authorized attempt lineage?

## Main features

- Three verdicts: VERIFIED, VIOLATED and INDETERMINATE. Evidence that
  cannot establish exactly once counting is never upgraded to verified.
- Named fault flags, which can co-occur (except that a unit already
  flagged indeterminate_lineage does not also get hash_unverified or
  scorer_unverified): missing, extra, duplicate_copy,
  conflicting_scores, hash_mismatch, scorer_mismatch, lineage_broken,
  indeterminate_lineage, hash_unverified, scorer_unverified,
  unresolved_status, aggregate_mismatch and aggregate_unverified.
  These are the exact flag keys returned in flag counts.
- Same score from two distinct attempts is indeterminate, not a proven
  duplicate. Identical scores do not prove one contribution.
- A failed or interrupted attempt may be superseded by a named
successor. Skipped and unscored attempts cannot be superseded under
any setting; doing so is VIOLATED.
  Replacing a scored attempt needs an explicit contract allowance.
- Absent content hash means unverified content, not matched content.
- Coverage, resolved only score, full population bounds and naive row
  score are reported as separate quantities. Bounds treat every
  unresolved slot as wrong, then as right. They are identification
  bounds, not confidence intervals. A slot with unverified content
  hash or scorer still counts as resolved for the bounds, so the
  bounds assume that unverified provenance is correct. The verdict
  stays INDETERMINATE in that case, and equal bounds beside an
  INDETERMINATE verdict do not upgrade it.
- Exact copies of a terminal scored attempt are flagged
  duplicate_copy and make the verdict VIOLATED, but the slot still
  resolves and counts in the bounds.
- An attempt id names one attempt for one slot. The same attempt id
  on two slots is flagged as a duplicate copy with broken lineage,
  and a scored record with no attempt id is indeterminate, since its
  lineage cannot be shown. A successor record needs its own attempt
  id: a scored record that names supersedes but has no attempt id of
  its own is VIOLATED, flagged lineage_broken and
  indeterminate_lineage. Only the terminal scored record carries
  provenance evidence. When a successor names a predecessor in
  another slot, lineage_broken flags the successor unit only; the
  predecessor unit is not flagged for that link. The content hash and scorer of a superseded
  predecessor are not compared with its successor.
- Exact copies of a superseded attempt row add nothing to the
  resolved score or bounds and are not flagged; if scored, they do
  count in the naive row score. Duplicate checks apply to terminal
  scored records and to attempt ids reused across slots.
- A reported aggregate can be checked against a declared convention.
  Conventions: resolved_only is successes over resolved slots,
  zero_policy is successes over intended slots, and naive_rows is
  the mean over all scored rows including extras and superseded
  rows. When naive_rows is declared, a matching number that counted
  repeated or extra scored rows gets aggregate_status
  counted_rows_not_units, raises the aggregate_mismatch flag, and
  makes the verdict VIOLATED.
- For resolved_only and zero_policy, any indeterminate lineage
  gives unverified inside the bounds and mismatch outside;
  resolved_only with nothing resolved behaves the same way. For
  naive_rows with no scored rows, any reported score is a mismatch
  and the verdict is VIOLATED. With no convention, verified also
  requires every slot resolved with no flags and no extras. When a
  convention is declared, aggregate_status verified means only that
  the reported number matches that convention arithmetic. It does
  not mean the units are clean. The overall verdict can still be
  INDETERMINATE, for example when scorer provenance is unverified.

## Installation

From PyPI:

```bash
pip install evallineage
```

From a local checkout:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
python benchmark/run_benchmark.py
```

## Usage

```python
from evallineage import Contract, ManifestUnit, ObservedRecord, reconcile

manifest = [
    ManifestUnit("u1", content_hash="h1"),
    ManifestUnit("u2", content_hash="h2"),
]
records = [
    ObservedRecord("u1", score=1, attempt_id="a1",
                   content_hash="h1", scorer_id="scorer-v1"),
    ObservedRecord("u2", score=0, attempt_id="a2",
                   content_hash="h2", scorer_id="scorer-v1"),
]
report = reconcile(manifest, records, Contract(scorer_id="scorer-v1"))
print(report.verdict)          # Verdict.VERIFIED
print(report.bound_low, report.bound_high)  # 0.5 0.5
```

Command line, with a JSON manifest list and JSONL records. A
manifest row is `{"unit_id": "u1", "slot": 1, "content_hash": "h1"}`
(slot and content_hash optional). A record row is
`{"unit_id": "u1", "score": 1, "attempt_id": "a1",
"content_hash": "h1", "scorer_id": "scorer-v1"}` with optional
`slot`, `status` (one of scored, failed, unscored, interrupted,
skipped; default scored), `supersedes` and `run_id`. Reported
aggregate conventions are `resolved_only`, `zero_policy` and
`naive_rows`, passed with `--reported-score` and
`--reported-convention`; `--allow-supersede-scored` permits a scored
attempt to be replaced by a named successor. Unknown fields and
duplicate JSON keys are rejected. `--tolerance` defaults to 1e-9
and must be below 1; a reported score rounded to 0.667 does not
match a true 2/3 at the default tolerance, so pass a tolerance that
covers your rounding. Attempt ids must be unique across all runs;
`run_id` and the manifest `stratum` field are informational only
and do not affect reconciliation.

```bash
evallineage reconcile --manifest manifest.json --records records.jsonl \
  --scorer-id scorer-v1
```

Exit status is 0 only for VERIFIED, 1 for VIOLATED or INDETERMINATE,
and 2 for bad input.

## Benchmark

`benchmark/run_benchmark.py` runs 23 deterministic hand labeled
scenarios (not held out), including: clean, shuffled, interruption with authorized resume,
duplicate copy, distinct attempt duplicates, conflicting scores,
missing, extra, missing plus extra at the same row count, changed
content, scorer change, failed and unlinked retry states, unverified
hash, aggregate faults, legitimate repetition slots and broken lineage.
It also runs a decision reversal where naive row counting picks system
A at 0.769 over system B at 0.700, while evallineage marks A violated
with bounds 0.50 to 0.70 and B verified at 0.70. This is an
eligibility reversal, not strict score dominance: A best bound
equals B verified score. Results are in
`benchmark/results.md` and `benchmark/results.json`.

The benchmark tests accounting logic on scripted evidence. It does not
measure provider behavior or model quality. One Inspect AI log
check with injected duplicates is included:
`benchmark/harness_repro_inspect.py` runs a
10-sample Inspect AI task through the real Inspect solver, scorer and
log pipeline with a deterministic stub solver (6 correct, 4 wrong),
then merges duplicate copies of three correct rows, to imitate a
concatenated resumed log. Naive row counting rises from 0.60 to 0.69;
evallineage marks the merged rows VIOLATED with duplicate_copy flags
and keeps the bounds at 0.60. The duplicate rows are injected by the
script; no Inspect retry or resume is exercised. It needs inspect_ai
installed, which is not a package dependency, and it is not a claim
about any provider. Recorded output from inspect-ai 0.3.298 is in
`benchmark/harness_results.json`.

## How this differs, and what it does not claim

Manifest against observed reconciliation for binary scores already
exists, including in the unaffiliated PyPI package evalledger. This package makes
no first, only, or general novelty claim. The narrow ground it tests
is attempt lineage authorization, scorer and content provenance
binding, aggregate convention checking, and an explicit indeterminate
verdict when the evidence cannot establish exactly once counting.
See PRIOR_ART.md for the primary sources and the name collision.

VERIFIED is not a safety guarantee. It means only that the supplied
records satisfy the supplied manifest and contract. Forged, incomplete,
or wrongly normalized records can still produce a verified verdict if
they are internally consistent, and a manifest built from the results
cannot detect missing units.

Scale is unmeasured. The benchmark uses 23 small scripted scenarios.
No million row claim is made, and no throughput or memory bound is
stated until a labeled large input run is recorded.

## Limits

- Binary scores only. Other metrics need metric specific aggregation
  and bounds, and are refused rather than approximated.
- The manifest must be fixed independently of the results. A manifest
  rebuilt from result rows cannot detect missing units.
- No harness adapters are included. Records must be normalized by the
  caller, with stable unit ids, attempt ids and content hashes.
- The verdict concerns counting integrity. It says nothing about
  whether the units, scorer or benchmark measure the right thing.

## Links

- Prior art and name collision record: PRIOR_ART.md
- Benchmark results: benchmark/results.md

## License

MIT. See LICENSE.
