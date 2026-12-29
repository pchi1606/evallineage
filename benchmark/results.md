# Benchmark results

Deterministic hand labeled scenarios (not held out). Labels were
written from each
scenario story, not derived from the reconciliation code.

Scenarios passed: 23 of 23.
Fault flag precision: 1.000.
Fault flag recall: 1.000.

| Scenario | Pass | Verdict | Resolved | Bounds | Naive rows |
| --- | --- | --- | --- | --- | --- |
| clean | True | VERIFIED | 10 | 0.60 to 0.60 | 0.600 |
| shuffle_clean | True | VERIFIED | 10 | 0.60 to 0.60 | 0.600 |
| interruption_resume_authorized | True | VERIFIED | 10 | 0.60 to 0.60 | 0.600 |
| retry_duplicate_copy | True | VIOLATED | 10 | 0.60 to 0.60 | 0.636 |
| duplicate_distinct_same_score | True | INDETERMINATE | 9 | 0.50 to 0.60 | 0.636 |
| duplicate_conflicting | True | VIOLATED | 9 | 0.50 to 0.60 | 0.545 |
| missing | True | VIOLATED | 9 | 0.60 to 0.70 | 0.667 |
| extra | True | VIOLATED | 10 | 0.60 to 0.60 | 0.636 |
| missing_plus_extra_same_row_count | True | VIOLATED | 9 | 0.60 to 0.70 | 0.700 |
| hash_mismatch_changed_content | True | VIOLATED | 9 | 0.50 to 0.60 | 0.600 |
| scorer_mismatch | True | VIOLATED | 9 | 0.50 to 0.60 | 0.600 |
| failed_unresolved | True | INDETERMINATE | 9 | 0.50 to 0.60 | 0.556 |
| failed_then_success_unlinked | True | INDETERMINATE | 9 | 0.50 to 0.60 | 0.600 |
| hash_unverified | True | INDETERMINATE | 10 | 0.60 to 0.60 | 0.600 |
| aggregate_mismatch | True | VIOLATED | 10 | 0.60 to 0.60 | 0.600 |
| aggregate_counted_rows_not_units | True | VIOLATED | 10 | 0.60 to 0.60 | 0.636 |
| legitimate_repetition_slots | True | VERIFIED | 11 | 0.55 to 0.55 | 0.545 |
| supersede_scored_not_allowed | True | VIOLATED | 9 | 0.50 to 0.60 | 0.636 |
| lineage_broken_unknown_predecessor | True | VIOLATED | 9 | 0.60 to 0.70 | 0.600 |
| attempt_id_reused_across_units | True | VIOLATED | 8 | 0.40 to 0.60 | 0.600 |
| scorer_unverified | True | INDETERMINATE | 10 | 0.60 to 0.60 | 0.600 |
| aggregate_unverified | True | INDETERMINATE | 9 | 0.50 to 0.60 | 0.556 |
| scored_record_without_attempt_id | True | INDETERMINATE | 9 | 0.60 to 0.70 | 0.600 |

## Decision reversal

Naive row scores: A 0.769, B 0.700. Naive winner: A.
Reconciled: A is VIOLATED with bounds 0.50 to 0.70. B is VERIFIED at 0.70.
Winner under a verified only rule: B. Reversed: True. Eligibility reversal, not strict
score dominance: A best bound equals B verified score.

Labeled fault flags total 45; 20 of them come from two scenarios
that repeat one fault across 10 units (hash_unverified and
scorer_unverified), so precision and recall are concentrated.
Precision and recall compare flag counts per scenario, not
which unit was flagged.

This benchmark tests accounting logic on scripted evidence. It does
not measure real harness behavior, provider behavior or model quality.
