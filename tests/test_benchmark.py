from run_benchmark import decision_reversal, run


def test_labeled_benchmark_all_pass():
    result = run()
    assert result["n_pass"] == result["n_scenarios"] == 23
    assert result["flag_precision"] == 1.0
    assert result["flag_recall"] == 1.0


def test_decision_reversal():
    rev = decision_reversal()
    assert rev["naive"]["winner"] == "A"
    assert rev["reconciled"]["winner_under_verified_only_rule"] == "B"
    assert rev["reversed"] is True
