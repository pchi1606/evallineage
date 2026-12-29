import pytest

from evallineage import Contract, ManifestUnit, ObservedRecord, Verdict, reconcile


def manifest(n=3):
    return [ManifestUnit(f"u{i}", content_hash=f"h{i}") for i in range(1, n + 1)]


def rec(i, score=1, **kw):
    kw.setdefault("attempt_id", f"a{i}")
    kw.setdefault("content_hash", f"h{i}")
    kw.setdefault("scorer_id", "s1")
    return ObservedRecord(f"u{i}", score=score, **kw)


CONTRACT = Contract(scorer_id="s1")


def test_clean_verified_and_order_free():
    records = [rec(3, 0), rec(1), rec(2)]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VERIFIED
    assert report.bound_low == report.bound_high == pytest.approx(2 / 3)
    assert report.flag_counts() == {}


def test_missing_and_extra_same_row_count():
    records = [rec(1), rec(2), ObservedRecord("x", score=1, attempt_id="ax",
                                              content_hash="hx", scorer_id="s1")]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VIOLATED
    assert report.flag_counts() == {"missing": 1, "extra": 1}


def test_same_score_distinct_attempts_is_indeterminate_not_duplicate():
    records = [rec(1), rec(1, attempt_id="a1b"), rec(2), rec(3, 0)]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.INDETERMINATE
    assert report.n_resolved == 2
    assert report.bound_low == pytest.approx(1 / 3)
    assert report.bound_high == pytest.approx(2 / 3)
    assert report.flag_counts() == {"indeterminate_lineage": 1}


def test_authorized_resume_after_interruption():
    records = [
        rec(1), rec(2),
        ObservedRecord("u3", status="interrupted", attempt_id="a3old",
                       content_hash="h3", scorer_id="s1"),
        rec(3, 0, attempt_id="a3new", supersedes="a3old"),
    ]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VERIFIED
    assert report.flag_counts() == {}


def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        reconcile([], [], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest() + manifest()[:1], [], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1, score=2)], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [ObservedRecord("u1", status="failed", score=0)], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [ObservedRecord("u1", status="mystery")], CONTRACT)


def test_aggregate_outside_bounds_is_mismatch_without_convention():
    records = [rec(1), rec(2), rec(3, 0)]
    report = reconcile(manifest(), records,
                       Contract(scorer_id="s1", reported_score=0.99))
    assert report.verdict is Verdict.VIOLATED
    assert report.aggregate_status == "mismatch"
    assert report.flag_counts() == {"aggregate_mismatch": 1}


def test_no_hash_means_unverified_not_matched():
    units = [ManifestUnit(f"u{i}") for i in range(1, 4)]
    records = [ObservedRecord(f"u{i}", score=1, attempt_id=f"a{i}", scorer_id="s1")
               for i in range(1, 4)]
    report = reconcile(units, records, CONTRACT)
    assert report.verdict is Verdict.INDETERMINATE
    assert report.n_resolved == 3
    assert report.flag_counts() == {"hash_unverified": 3}


def test_orphan_terminal_failure_beside_authorized_resume():
    records = [
        rec(1), rec(2),
        ObservedRecord("u3", status="failed", attempt_id="a3old",
                       content_hash="h3", scorer_id="s1"),
        rec(3, 0, attempt_id="a3new", supersedes="a3old"),
        ObservedRecord("u3", status="failed", attempt_id="a3orphan",
                       content_hash="h3", scorer_id="s1"),
    ]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.INDETERMINATE
    assert report.n_resolved == 2
    assert report.flag_counts() == {"indeterminate_lineage": 1}


def test_disconnected_cycle_is_broken():
    records = [
        rec(1), rec(2),
        ObservedRecord("u3", status="failed", attempt_id="a3x", supersedes="a3y",
                       content_hash="h3", scorer_id="s1"),
        ObservedRecord("u3", status="failed", attempt_id="a3y", supersedes="a3x",
                       content_hash="h3", scorer_id="s1"),
        rec(3, 0, attempt_id="a3z"),
    ]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VIOLATED
    assert report.flag_counts() == {"lineage_broken": 1}


def test_same_attempt_id_conflicting_scores_order_free():
    base = [rec(1), rec(1, score=0), rec(2), rec(3, 0)]
    for records in (base, list(reversed(base))):
        report = reconcile(manifest(), records, CONTRACT)
        assert report.verdict is Verdict.VIOLATED
        assert report.n_resolved == 2
        assert (report.bound_low, report.bound_high) == (1 / 3, 2 / 3)
        assert report.flag_counts() == {
            "conflicting_scores": 1, "duplicate_copy": 1,
            "indeterminate_lineage": 1, "lineage_broken": 1}


def test_allowed_scored_replacement_naive_aggregate_flagged():
    records = [
        rec(1, score=0, attempt_id="a1old"),
        rec(1, score=1, attempt_id="a1new", supersedes="a1old"),
        rec(2), rec(3, 0),
    ]
    contract = Contract(scorer_id="s1", allow_supersede_scored=True,
                        reported_score=0.5, reported_convention="naive_rows")
    report = reconcile(manifest(), records, contract)
    assert report.verdict is Verdict.VIOLATED
    assert report.aggregate_status == "counted_rows_not_units"
    assert report.flag_counts() == {"aggregate_mismatch": 1}


def test_skipped_attempt_may_not_be_superseded_by_default():
    records = [
        rec(1), rec(2),
        ObservedRecord("u3", status="skipped", attempt_id="a3old",
                       content_hash="h3", scorer_id="s1"),
        rec(3, 0, attempt_id="a3new", supersedes="a3old"),
    ]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VIOLATED
    assert report.flag_counts() == {
        "indeterminate_lineage": 1, "lineage_broken": 1}


def test_undeclared_scorer_is_unverified_not_verified():
    records = [rec(1), rec(2), rec(3, 0)]
    report = reconcile(manifest(), records, Contract())
    assert report.verdict is Verdict.INDETERMINATE
    assert report.flag_counts() == {"scorer_unverified": 3}


def test_validation_rejects_alias_slots_and_bad_tolerance():
    with pytest.raises(ValueError):
        reconcile(manifest(), [ObservedRecord("u1", slot=True, score=1)], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(scorer_id="s1", tolerance=float("nan")))
    with pytest.raises(ValueError):
        reconcile([ManifestUnit("u1", content_hash="")], [], CONTRACT)

def test_attempt_id_reused_across_units_is_violated():
    records = [rec(1), rec(2, attempt_id="a1"), rec(3, 0)]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VIOLATED
    assert report.flag_counts() == {"duplicate_copy": 2, "lineage_broken": 2}
    assert report.n_resolved == 1


def test_scored_record_without_attempt_id_is_indeterminate():
    records = [rec(1), rec(2), ObservedRecord(
        "u3", score=0, content_hash="h3", scorer_id="s1")]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.INDETERMINATE
    assert report.flag_counts() == {"indeterminate_lineage": 1}
    assert report.n_resolved == 2


def test_convention_without_score_and_string_score_rejected():
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1), rec(2), rec(3, 0)],
                  Contract(scorer_id="s1", reported_convention="resolved_only"))
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1, score="1"), rec(2), rec(3, 0)], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(scorer_id="s1", tolerance="x"))

def test_unhashable_manifest_unit_id_is_value_error():
    with pytest.raises(ValueError):
        reconcile([ManifestUnit(["u"])], [], CONTRACT)


def test_aggregate_verified_scope_with_explicit_convention():
    records = [ObservedRecord("u1", score=1, attempt_id="a1"),
               ObservedRecord("u2", score=0, attempt_id="a2"),
               ObservedRecord("u3", score=0, attempt_id="a3")]
    report = reconcile(manifest(), records, Contract(
        reported_convention="resolved_only", reported_score=1 / 3))
    assert report.aggregate_status == "verified"
    assert report.verdict is Verdict.INDETERMINATE


def test_naive_rows_failed_unit_is_not_counted_rows():
    records = [rec(1), rec(2, 0), ObservedRecord(
        "u3", status="failed", attempt_id="a3", content_hash="h3",
        scorer_id="s1")]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=0.5,
        reported_convention="naive_rows"))
    assert report.aggregate_status == "verified"
    assert report.verdict is Verdict.INDETERMINATE


def test_naive_rows_allowed_replacement_counts_rows():
    records = [rec(1, attempt_id="a1-old"),
               rec(1, attempt_id="a1-new", supersedes="a1-old"),
               rec(2), rec(3, 1)]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", allow_supersede_scored=True,
        reported_score=1.0, reported_convention="naive_rows"))
    assert report.aggregate_status == "counted_rows_not_units"


def test_oversized_numbers_and_wrong_types_are_value_error():
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1, score=10 ** 400)], CONTRACT)
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(
            scorer_id="s1", reported_score=10 ** 400))
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(
            scorer_id="s1", tolerance=10 ** 400))
    with pytest.raises(ValueError):
        reconcile(manifest(), [{"unit_id": "u1"}], CONTRACT)


def test_duplicate_superseded_copies_not_flagged():
    old = ObservedRecord("u1", status="interrupted", attempt_id="a1-old",
                         content_hash="h1", scorer_id="s1")
    records = [old, old, rec(1, attempt_id="a1-new", supersedes="a1-old"),
               rec(2), rec(3, 0)]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VERIFIED
    assert report.flag_counts() == {}


def test_non_bool_allowance_and_falsy_contract_rejected():
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(
            scorer_id="s1", allow_supersede_scored="false"))
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], {})


def test_naive_rows_unscored_extra_not_counted_rows():
    records = [rec(1), rec(2, 0), rec(3, 0),
               ObservedRecord("x1", status="failed", attempt_id="ax")]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=1 / 3,
        reported_convention="naive_rows"))
    assert report.aggregate_status == "verified"
    assert "extra" in report.flag_counts()


def test_documented_statuses_and_aggregate_indeterminate():
    for status in ("failed", "unscored", "interrupted", "skipped"):
        records = [rec(1), rec(2), ObservedRecord(
            "u3", status=status, attempt_id="a3", content_hash="h3",
            scorer_id="s1")]
        assert reconcile(manifest(), records, CONTRACT).n_resolved == 2
    records = [rec(1), rec(2), ObservedRecord(
        "u3", score=0, content_hash="h3", scorer_id="s1")]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=2 / 3,
        reported_convention="resolved_only"))
    assert report.aggregate_status == "unverified"
    assert report.verdict is Verdict.INDETERMINATE
    assert report.to_dict()["tolerance"] == 1e-9
    with pytest.raises(ValueError):
        reconcile(manifest(), [rec(1)], Contract(
            scorer_id="s1", tolerance=1.0))


def test_impossible_aggregate_nothing_resolved_is_mismatch():
    records = [ObservedRecord("u1", status="failed", attempt_id="a1"),
               ObservedRecord("u2", status="failed", attempt_id="a2"),
               ObservedRecord("u3", status="failed", attempt_id="a3")]
    bad = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=5.0,
        reported_convention="resolved_only"))
    assert bad.aggregate_status == "mismatch"
    ok = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=0.5,
        reported_convention="resolved_only"))
    assert ok.aggregate_status == "unverified"


def test_zero_policy_and_supersede_rules():
    records = [rec(1), rec(2), ObservedRecord(
        "u3", status="failed", attempt_id="a3", content_hash="h3",
        scorer_id="s1")]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=2 / 3,
        reported_convention="zero_policy"))
    assert report.aggregate_status == "verified"
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", reported_score=1.0,
        reported_convention="zero_policy"))
    assert report.aggregate_status == "mismatch"
    for status in ("skipped", "unscored"):
        records = [ObservedRecord(
            "u1", status=status, attempt_id="a1-old",
            content_hash="h1", scorer_id="s1"),
            rec(1, attempt_id="a1-new", supersedes="a1-old"),
            rec(2), rec(3, 0)]
        report = reconcile(manifest(), records, CONTRACT)
        assert report.verdict is Verdict.VIOLATED
    records = [ObservedRecord(
        "u1", status="failed", attempt_id="a1-old",
        content_hash="h1", scorer_id="s1"),
        ObservedRecord("u1", score=1, content_hash="h1",
                       scorer_id="s1", supersedes="a1-old"),
        rec(2), rec(3, 0)]
    report = reconcile(manifest(), records, CONTRACT)
    assert report.verdict is Verdict.VIOLATED
    assert report.flag_counts() == {
        "indeterminate_lineage": 1, "lineage_broken": 1}


def test_superseded_scored_copy_counts_in_naive_row_score_only():
    old = rec(1, 0, attempt_id="a1-old")
    records = [old, old,
               rec(1, 1, attempt_id="a1-new", supersedes="a1-old"),
               rec(2), rec(3, 0)]
    report = reconcile(manifest(), records, Contract(
        scorer_id="s1", allow_supersede_scored=True))
    assert report.verdict is Verdict.VERIFIED
    assert report.flag_counts() == {}
    assert report.naive_row_score == pytest.approx(0.4)
    assert report.bound_low == report.bound_high == pytest.approx(2 / 3)


def test_naive_rows_with_no_scored_rows_is_mismatch():
    report = reconcile(manifest(), [], Contract(
        scorer_id="s1", reported_score=0.5,
        reported_convention="naive_rows"))
    assert report.verdict is Verdict.VIOLATED
    assert report.aggregate_status == "mismatch"
    assert report.flag_counts() == {
        "missing": 3, "aggregate_mismatch": 1}


def test_allowed_replacement_predecessor_hash_not_compared():
    """Only the terminal record carries provenance evidence.

    A superseded scored predecessor with a wrong content hash does
    not flag the unit when scored replacement is allowed and the
    successor itself is clean. This pins the README rule.
    """
    records = [
        ObservedRecord("u1", score=0, attempt_id="a1-old",
                       content_hash="wrong", scorer_id="s1"),
        rec(1, attempt_id="a1-new", supersedes="a1-old"),
        rec(2), rec(3, 0),
    ]
    contract = Contract(scorer_id="s1", allow_supersede_scored=True)
    report = reconcile(manifest(), records, contract)
    assert report.verdict is Verdict.VERIFIED
    assert report.flag_counts() == {}
