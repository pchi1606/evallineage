"""Real-harness reproduction using Inspect AI (inspect_ai).

Runs a 10-sample Inspect task through the real Inspect solver,
scorer and log pipeline. The solver is a deterministic stub that
answers the first six samples correctly and the rest incorrectly;
no model or provider behavior is measured. The scored samples are
then read back from the Inspect log, normalized to evallineage
records, and reconciled twice: once clean, and once after merging
in duplicate copies of three correct rows, to imitate a
concatenated resumed log. Naive row
counting rises on the merged rows; evallineage must flag the
duplicates and keep the bounds at 0.60.

Requires inspect_ai, which is not a package dependency:
    pip install inspect-ai
    python benchmark/harness_repro_inspect.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evallineage import Contract, ManifestUnit, ObservedRecord, reconcile  # noqa: E402


def main() -> int:
    try:
        from inspect_ai import Task
        from inspect_ai import eval as inspect_eval
        from inspect_ai.dataset import Sample
        from inspect_ai.model import ModelOutput
        from inspect_ai.scorer import match
        from inspect_ai.solver import solver
    except ImportError:
        print("inspect_ai is not installed; reproduction not run")
        return 2

    @solver
    def stub_solver():
        async def solve(state, generate):
            # Deterministic stub: correct for u1..u6, wrong after.
            number = int(state.sample_id[1:])
            answer = str(number) if number <= 6 else "0"
            state.output = ModelOutput.from_content(
                model="stub", content=answer)
            return state

        return solve

    samples = [
        Sample(input=f"What is {i}+0? Answer with just the number.",
               target=str(i), id=f"u{i}")
        for i in range(1, 11)
    ]
    task = Task(dataset=samples, solver=[stub_solver()], scorer=match())
    with tempfile.TemporaryDirectory() as log_dir:
        logs = inspect_eval(task, model="mockllm/model",
                            log_dir=log_dir, display="none")
        log = logs[0]
        logged_samples = list(log.samples or [])
    assert log.status == "success" and log.samples is not None
    assert len(logged_samples) == 10

    manifest = []
    records = []
    for sample in samples:
        digest = hashlib.sha256(sample.input.encode()).hexdigest()
        manifest.append(ManifestUnit(sample.id, content_hash=digest))
    for logged in logged_samples:
        score = logged.scores["match"].value
        digest = hashlib.sha256(
            str(logged.input).encode()).hexdigest()
        records.append(ObservedRecord(
            logged.id,
            score=1 if score == "C" else 0,
            attempt_id=f"inspect-{logged.id}-epoch{logged.epoch}",
            content_hash=digest,
            scorer_id="inspect-match",
        ))

    contract = Contract(scorer_id="inspect-match")
    clean = reconcile(manifest, records, contract)
    # Merged resumed log: duplicate copies of three correct rows.
    correct = [r for r in records if r.score == 1][:3]
    merged = reconcile(manifest, records + correct, contract)
    result = {
        "harness": "inspect_ai",
        "samples": len(records),
        "clean": {
            "verdict": clean.verdict.value,
            "naive_row_score": clean.naive_row_score,
            "bounds": [clean.bound_low, clean.bound_high],
        },
        "merged_duplicate_rows": {
            "verdict": merged.verdict.value,
            "naive_row_score": merged.naive_row_score,
            "bounds": [merged.bound_low, merged.bound_high],
            "flags": merged.flag_counts(),
        },
    }
    print(json.dumps(result, indent=2))
    ok = (
        clean.verdict.value == "VERIFIED"
        and clean.bound_low == clean.bound_high == 0.6
        and merged.verdict.value == "VIOLATED"
        and merged.flag_counts().get("duplicate_copy") == 3
        and merged.bound_low == merged.bound_high == 0.6
        and merged.naive_row_score > clean.naive_row_score
    )
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
