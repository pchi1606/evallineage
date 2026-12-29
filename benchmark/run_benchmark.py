"""Deterministic labeled benchmark for evallineage reconciliation.

Ground truth labels below are written by hand from each scenario story.
They are not derived by running the reconciliation code. A scenario
passes only if verdict, resolved count, successes, every labeled
fault flag and flag count, aggregate status, bounds and coverage all
match the report. Bounds and coverage are derived from the labeled
resolved count and successes, so they are not independent checks.
The expected aggregate status is stored with each scenario.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evallineage import Contract, ManifestUnit, ObservedRecord, reconcile  # noqa: E402

SCORES = {f"u{i}": (1 if i <= 6 else 0) for i in range(1, 11)}


def manifest(hashes=True, extra_slot=False):
    units = [
        ManifestUnit(f"u{i}", content_hash=f"h{i}" if hashes else None)
        for i in range(1, 11)
    ]
    if extra_slot:
        units.append(ManifestUnit("u1", slot=2, content_hash="h1"))
    return units


def rec(unit, score=None, **kw):
    i = unit[1:]
    kw.setdefault("attempt_id", f"a-{unit}-{kw.get('slot', 1)}")
    kw.setdefault("content_hash", f"h{i}")
    kw.setdefault("scorer_id", "scorer-v1")
    return ObservedRecord(unit, score=SCORES[unit] if score is None else score, **kw)


def clean():
    return [rec(f"u{i}") for i in range(1, 11)]


def replace(records, unit, new):
    return [r for r in records if r.unit_id != unit] + new


CONTRACT = Contract(scorer_id="scorer-v1")


def scenarios():
    s = []

    def add(name, records, verdict, k, successes, flags, man=None,
            contract=CONTRACT, flag_counts=None,
            aggregate_status="not_reported"):
        s.append(
            {
                "name": name,
                "manifest": man or manifest(),
                "records": records,
                "contract": contract,
                "expected": {
                    "verdict": verdict,
                    "n_resolved": k,
                    "successes": successes,
                    "flags": flags,
                    "flag_counts": flag_counts
                    or {flag: 1 for flag in flags},
                    "aggregate_status": aggregate_status,
                },
            }
        )

    add("clean", clean(), "VERIFIED", 10, 6, [])
    add("shuffle_clean", list(reversed(clean())), "VERIFIED", 10, 6, [])
    resumed = replace(
        replace(clean(), "u9", [
            ObservedRecord("u9", status="interrupted", attempt_id="a-u9-old",
                           content_hash="h9", scorer_id="scorer-v1"),
            rec("u9", attempt_id="a-u9-new", supersedes="a-u9-old"),
        ]),
        "u10", [
            ObservedRecord("u10", status="interrupted", attempt_id="a-u10-old",
                           content_hash="h10", scorer_id="scorer-v1"),
            rec("u10", attempt_id="a-u10-new", supersedes="a-u10-old"),
        ],
    )
    add("interruption_resume_authorized", resumed, "VERIFIED", 10, 6, [])
    add("retry_duplicate_copy", clean() + [rec("u1")], "VIOLATED", 10, 6,
        ["duplicate_copy"])
    add("duplicate_distinct_same_score",
        clean() + [rec("u1", attempt_id="a-u1-other")],
        "INDETERMINATE", 9, 5, ["indeterminate_lineage"])
    add("duplicate_conflicting",
        clean() + [rec("u1", score=0, attempt_id="a-u1-other")],
        "VIOLATED", 9, 5, ["conflicting_scores", "indeterminate_lineage"])
    add("missing", [r for r in clean() if r.unit_id != "u10"],
        "VIOLATED", 9, 6, ["missing"])
    add("extra", clean() + [ObservedRecord("x1", score=1, attempt_id="a-x1",
                                           content_hash="hx", scorer_id="scorer-v1")],
        "VIOLATED", 10, 6, ["extra"])
    add("missing_plus_extra_same_row_count",
        [r for r in clean() if r.unit_id != "u10"]
        + [ObservedRecord("x1", score=1, attempt_id="a-x1",
                          content_hash="hx", scorer_id="scorer-v1")],
        "VIOLATED", 9, 6, ["missing", "extra"])
    add("hash_mismatch_changed_content",
        replace(clean(), "u3", [rec("u3", content_hash="h3-changed")]),
        "VIOLATED", 9, 5, ["hash_mismatch"])
    add("scorer_mismatch",
        replace(clean(), "u4", [rec("u4", scorer_id="scorer-v2")]),
        "VIOLATED", 9, 5, ["scorer_mismatch"])
    add("failed_unresolved",
        replace(clean(), "u5", [ObservedRecord(
            "u5", status="failed", attempt_id="a-u5",
            content_hash="h5", scorer_id="scorer-v1")]),
        "INDETERMINATE", 9, 5, ["unresolved_status"])
    add("failed_then_success_unlinked",
        replace(clean(), "u6", [
            ObservedRecord("u6", status="failed", attempt_id="a-u6-old",
                           content_hash="h6", scorer_id="scorer-v1"),
            rec("u6", attempt_id="a-u6-new"),
        ]),
        "INDETERMINATE", 9, 5, ["indeterminate_lineage"])
    no_hash_records = [
        ObservedRecord(r.unit_id, score=r.score, attempt_id=r.attempt_id,
                       scorer_id="scorer-v1")
        for r in clean()
    ]
    add("hash_unverified", no_hash_records, "INDETERMINATE", 10, 6,
        ["hash_unverified"], man=manifest(hashes=False),
        flag_counts={"hash_unverified": 10})
    add("aggregate_mismatch", clean(), "VIOLATED", 10, 6,
        ["aggregate_mismatch"],
        contract=Contract(scorer_id="scorer-v1", reported_score=0.9,
                          reported_convention="resolved_only"),
        aggregate_status="mismatch")
    add("aggregate_counted_rows_not_units", clean() + [rec("u1")],
        "VIOLATED", 10, 6, ["duplicate_copy", "aggregate_mismatch"],
        contract=Contract(scorer_id="scorer-v1", reported_score=7 / 11,
                          reported_convention="naive_rows"),
        aggregate_status="counted_rows_not_units")
    add("legitimate_repetition_slots",
        clean() + [rec("u1", score=0, slot=2, attempt_id="a-u1-2")],
        "VERIFIED", 11, 6, [], man=manifest(extra_slot=True))
    add("supersede_scored_not_allowed",
        replace(clean(), "u2", [
            rec("u2", attempt_id="a-u2-old"),
            rec("u2", attempt_id="a-u2-new", supersedes="a-u2-old"),
        ]),
        "VIOLATED", 9, 5, ["lineage_broken", "indeterminate_lineage"])
    add("lineage_broken_unknown_predecessor",
        replace(clean(), "u7", [rec("u7", supersedes="a-ghost")]),
        "VIOLATED", 9, 6, ["lineage_broken"])
    cross = clean()
    cross[1] = rec("u2", attempt_id="a-u1-1")
    add("attempt_id_reused_across_units", cross,
        "VIOLATED", 8, 4, ["duplicate_copy", "lineage_broken"],
        flag_counts={"duplicate_copy": 2, "lineage_broken": 2})
    add("scorer_unverified",
        [ObservedRecord(r.unit_id, score=r.score, attempt_id=r.attempt_id,
                        content_hash=r.content_hash) for r in clean()],
        "INDETERMINATE", 10, 6, ["scorer_unverified"],
        flag_counts={"scorer_unverified": 10})
    add("aggregate_unverified",
        replace(clean(), "u5", [ObservedRecord(
            "u5", status="failed", attempt_id="a-u5",
            content_hash="h5", scorer_id="scorer-v1")]),
        "INDETERMINATE", 9, 5,
        ["unresolved_status", "aggregate_unverified"],
        contract=Contract(scorer_id="scorer-v1", reported_score=0.55),
        aggregate_status="unverified")
    add("scored_record_without_attempt_id",
        replace(clean(), "u8", [ObservedRecord(
            "u8", score=SCORES["u8"], content_hash="h8",
            scorer_id="scorer-v1")]),
        "INDETERMINATE", 9, 6, ["indeterminate_lineage"])
    return s


def decision_reversal():
    """Naive row counting picks A. evallineage picks verified B."""
    man = manifest()
    a_records = []
    for i in range(1, 6):  # five correct units, each row duplicated
        a_records += [rec(f"u{i}"), rec(f"u{i}")]
    for i in range(6, 9):  # three wrong units; u9 and u10 missing
        a_records.append(rec(f"u{i}", score=0))
    b_scores = {f"u{i}": (1 if i <= 7 else 0) for i in range(1, 11)}
    b_records = [
        ObservedRecord(f"u{i}", score=b_scores[f"u{i}"], attempt_id=f"b-u{i}",
                       content_hash=f"h{i}", scorer_id="scorer-v1")
        for i in range(1, 11)
    ]
    a = reconcile(man, a_records, CONTRACT)
    b = reconcile(man, b_records, CONTRACT)
    return {
        "naive": {"A": a.naive_row_score, "B": b.naive_row_score,
                  "winner": "A" if a.naive_row_score > b.naive_row_score else "B"},
        "reconciled": {
            "A": {"verdict": a.verdict.value, "bounds": [a.bound_low, a.bound_high],
                  "resolved_only": a.resolved_only_score, "flags": a.flag_counts()},
            "B": {"verdict": b.verdict.value, "bounds": [b.bound_low, b.bound_high],
                  "resolved_only": b.resolved_only_score, "flags": b.flag_counts()},
            "winner_under_verified_only_rule": (
                "B" if b.verdict.value == "VERIFIED" and a.verdict.value != "VERIFIED"
                else "A" if a.verdict.value == "VERIFIED" and b.verdict.value != "VERIFIED"
                else "none"),
        },
        "reversed": a.naive_row_score > b.naive_row_score
        and b.verdict.value == "VERIFIED"
        and a.verdict.value != "VERIFIED"
        and a.bound_high <= b.bound_low,
        "kind": ("eligibility reversal, not strict score dominance: "
                 f"A best bound {a.bound_high} against B verified "
                 f"score {b.bound_low}"),
    }


def run():
    rows = []
    labeled = detected = true_positive = 0
    for sc in scenarios():
        report = reconcile(sc["manifest"], sc["records"], sc["contract"])
        exp = sc["expected"]
        flags = set(report.flag_counts())
        expected_counts = exp["flag_counts"]
        n = len(sc["manifest"])
        expected_bounds = [exp["successes"] / n,
                           (exp["successes"] + n - exp["n_resolved"]) / n]
        expected_status = exp["aggregate_status"]
        passed = (
            report.aggregate_status == expected_status
            and report.verdict.value == exp["verdict"]
            and report.n_resolved == exp["n_resolved"]
            and report.successes == exp["successes"]
            and flags == set(exp["flags"])
            and report.flag_counts() == expected_counts
            and [report.bound_low, report.bound_high] == expected_bounds
            and report.coverage == exp["n_resolved"] / n
        )
        labeled += sum(expected_counts.values())
        detected += sum(report.flag_counts().values())
        true_positive += sum(
            min(expected_counts.get(flag, 0), count)
            for flag, count in report.flag_counts().items())
        rows.append({
            "scenario": sc["name"],
            "pass": passed,
            "expected": {**exp,
                         "aggregate_status": expected_status,
                         "bounds": expected_bounds,
                         "coverage": exp["n_resolved"] / n},
            "actual": {
                "verdict": report.verdict.value,
                "n_resolved": report.n_resolved,
                "successes": report.successes,
                "coverage": report.coverage,
                "bounds": [report.bound_low, report.bound_high],
                "naive_row_score": report.naive_row_score,
                "flags": sorted(flags),
                "flag_counts": report.flag_counts(),
                "aggregate_status": report.aggregate_status,
            },
        })
    reversal = decision_reversal()
    return {
        "n_scenarios": len(rows),
        "n_pass": sum(r["pass"] for r in rows),
        "flag_precision": true_positive / detected if detected else 1.0,
        "flag_recall": true_positive / labeled if labeled else 1.0,
        "scenarios": rows,
        "decision_reversal": reversal,
    }


def main():
    result = run()
    out_dir = Path(__file__).resolve().parent
    (out_dir / "results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Benchmark results",
        "",
        "Deterministic hand labeled scenarios (not held out). Labels were",
        "written from each",
        "scenario story, not derived from the reconciliation code.",
        "",
        f"Scenarios passed: {result['n_pass']} of {result['n_scenarios']}.",
        f"Fault flag precision: {result['flag_precision']:.3f}.",
        f"Fault flag recall: {result['flag_recall']:.3f}.",
        "",
        "| Scenario | Pass | Verdict | Resolved | Bounds | Naive rows |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["scenarios"]:
        a = row["actual"]
        naive = "none" if a["naive_row_score"] is None else f"{a['naive_row_score']:.3f}"
        lines.append(
            f"| {row['scenario']} | {row['pass']} | {a['verdict']} | "
            f"{a['n_resolved']} | {a['bounds'][0]:.2f} to {a['bounds'][1]:.2f} | {naive} |"
        )
    rev = result["decision_reversal"]
    lines += [
        "",
        "## Decision reversal",
        "",
        f"Naive row scores: A {rev['naive']['A']:.3f}, B {rev['naive']['B']:.3f}. "
        f"Naive winner: {rev['naive']['winner']}.",
        f"Reconciled: A is {rev['reconciled']['A']['verdict']} with bounds "
        f"{rev['reconciled']['A']['bounds'][0]:.2f} to {rev['reconciled']['A']['bounds'][1]:.2f}. "
        f"B is {rev['reconciled']['B']['verdict']} at {rev['reconciled']['B']['bounds'][0]:.2f}.",
        f"Winner under a verified only rule: "
        f"{rev['reconciled']['winner_under_verified_only_rule']}. "
        f"Reversed: {rev['reversed']}. Eligibility reversal, not strict",
        "score dominance: A best bound equals B verified score.",
        "",
        f"Labeled fault flags total {sum(sum(r['expected']['flag_counts'].values()) for r in result['scenarios'])}; "
        f"{sum(r['expected']['flag_counts'].get(f,0) for r in result['scenarios'] for f in ('hash_unverified','scorer_unverified'))} of them come from two scenarios",
        "that repeat one fault across 10 units (hash_unverified and",
        "scorer_unverified), so precision and recall are concentrated.",
        "Precision and recall compare flag counts per scenario, not",
        "which unit was flagged.",
        "",
        "This benchmark tests accounting logic on scripted evidence. It does",
        "not measure real harness behavior, provider behavior or model quality.",
        "",
    ]
    (out_dir / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{result['n_pass']}/{result['n_scenarios']} scenarios pass; "
          f"precision {result['flag_precision']:.3f}; "
          f"recall {result['flag_recall']:.3f}; "
          f"reversal {rev['reversed']}")
    return 0 if result["n_pass"] == result["n_scenarios"] and rev["reversed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
