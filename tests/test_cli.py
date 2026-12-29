import json

from evallineage.cli import main


def _write(tmp_path, records_text):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(
        [{"unit_id": "u1", "content_hash": "h1"}]), encoding="utf-8")
    records = tmp_path / "records.jsonl"
    records.write_text(records_text, encoding="utf-8")
    return str(manifest), str(records)


def test_cli_exit_codes(tmp_path):
    good = json.dumps({"unit_id": "u1", "score": 1, "attempt_id": "a1",
                       "content_hash": "h1", "scorer_id": "s1"}) + "\n"
    m, r = _write(tmp_path, good)
    assert main(["reconcile", "--manifest", m, "--records", r,
                 "--scorer-id", "s1"]) == 0
    m, r = _write(tmp_path, "")
    assert main(["reconcile", "--manifest", m, "--records", r,
                 "--scorer-id", "s1"]) == 1
    m, r = _write(tmp_path, "not json\n")
    assert main(["reconcile", "--manifest", m, "--records", r]) == 2


def test_cli_jsonl_unicode_line_separator_in_string(tmp_path):
    row = ('{"unit_id": "u1", "score": 1, "attempt_id": "a\u2028b", '
           '"content_hash": "h1", "scorer_id": "s1"}\n')
    m, r = _write(tmp_path, row)
    assert main(["reconcile", "--manifest", m, "--records", r,
                 "--scorer-id", "s1"]) == 0


def test_cli_duplicate_json_keys_rejected(tmp_path):
    row = ('{"unit_id": "u1", "score": 0, "score": 1, '
           '"attempt_id": "a1", "content_hash": "h1", '
           '"scorer_id": "s1"}\n')
    m, r = _write(tmp_path, row)
    assert main(["reconcile", "--manifest", m, "--records", r,
                 "--scorer-id", "s1"]) == 2


def test_cli_options_and_bad_input(tmp_path):
    good = json.dumps({"unit_id": "u1", "score": 1, "attempt_id": "a1",
                       "content_hash": "h1", "scorer_id": "s1"}) + "\n"
    m, r = _write(tmp_path, good)
    assert main(["reconcile", "--manifest", m, "--records", r,
                 "--scorer-id", "s1", "--reported-score", "1.0",
                 "--reported-convention", "resolved_only",
                 "--tolerance", "0.001",
                 "--allow-supersede-scored"]) == 0
    m, r = _write(tmp_path, '{"unit_id": "u1", "bogus": 1}\n')
    assert main(["reconcile", "--manifest", m, "--records", r]) == 2
    m, r = _write(tmp_path, "[" * 5000 + "]" * 5000 + "\n")
    assert main(["reconcile", "--manifest", m, "--records", r]) == 2
