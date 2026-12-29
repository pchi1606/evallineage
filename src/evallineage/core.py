"""Membership, lineage and provenance reconciliation for completed evaluations.

The question answered here is narrow: can the supplied evidence establish
that every intended unit contributed to a binary score exactly once, under
the intended content and scorer, through an authorized attempt lineage?

Three verdicts are possible. VERIFIED means the evidence establishes it.
VIOLATED means the evidence contradicts it. INDETERMINATE means the
evidence cannot establish it, for example when two scored attempts exist
with no lineage relation between them. Presence in a file is never treated
as proof of exactly once counting.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum


class Verdict(str, Enum):
    VERIFIED = "VERIFIED"
    VIOLATED = "VIOLATED"
    INDETERMINATE = "INDETERMINATE"


STATUSES = ("scored", "failed", "unscored", "interrupted", "skipped")


@dataclass(frozen=True)
class ManifestUnit:
    """One intended slot. Repetitions are explicit slots, never a count."""

    unit_id: str
    slot: int = 1
    content_hash: str | None = None
    stratum: str | None = None

    @property
    def key(self) -> tuple[str, int]:
        return (self.unit_id, self.slot)


@dataclass(frozen=True)
class ObservedRecord:
    """One observed attempt record for a unit slot."""

    unit_id: str
    slot: int = 1
    score: float | None = None
    status: str = "scored"
    attempt_id: str | None = None
    supersedes: str | None = None
    content_hash: str | None = None
    scorer_id: str | None = None
    run_id: str | None = None

    @property
    def key(self) -> tuple[str, int]:
        return (self.unit_id, self.slot)


@dataclass(frozen=True)
class Contract:
    """Declared scoring and retry rules. Undeclared rules are not invented."""

    scorer_id: str | None = None
    allow_supersede_scored: bool = False
    reported_score: float | None = None
    reported_convention: str | None = None  # resolved_only, zero_policy, naive_rows
    tolerance: float = 1e-9


@dataclass
class UnitReport:
    unit_id: str
    slot: int
    flags: list[str] = field(default_factory=list)
    resolved_score: float | None = None
    n_records: int = 0
    n_terminal_scored: int = 0

    @property
    def resolved(self) -> bool:
        return self.resolved_score is not None


@dataclass
class Report:
    verdict: Verdict
    units: list[UnitReport]
    extra_keys: list[tuple[str, int]]
    n_intended: int
    n_resolved: int
    successes: float
    coverage: float
    resolved_only_score: float | None
    bound_low: float
    bound_high: float
    naive_row_score: float | None
    aggregate_status: str
    reasons: list[str]
    aggregate_flag: str | None = None
    reported_score: float | None = None
    reported_convention: str | None = None
    tolerance: float = 1e-9

    def flag_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for unit in self.units:
            for flag in unit.flags:
                counts[flag] = counts.get(flag, 0) + 1
        if self.extra_keys:
            counts["extra"] = counts.get("extra", 0) + len(self.extra_keys)
        if self.aggregate_flag:
            counts[self.aggregate_flag] = counts.get(self.aggregate_flag, 0) + 1
        return counts

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict.value,
            "n_intended": self.n_intended,
            "n_resolved": self.n_resolved,
            "successes": self.successes,
            "coverage": self.coverage,
            "resolved_only_score": self.resolved_only_score,
            "bounds": [self.bound_low, self.bound_high],
            "naive_row_score": self.naive_row_score,
            "aggregate_status": self.aggregate_status,
            "reported_score": self.reported_score,
            "reported_convention": self.reported_convention,
            "tolerance": self.tolerance,
            "extra_keys": [list(k) for k in self.extra_keys],
            "flag_counts": self.flag_counts(),
            "reasons": self.reasons,
            "units": [
                {
                    "unit_id": u.unit_id,
                    "slot": u.slot,
                    "flags": u.flags,
                    "resolved_score": u.resolved_score,
                    "n_records": u.n_records,
                    "n_terminal_scored": u.n_terminal_scored,
                }
                for u in self.units
            ],
        }


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _validate(manifest, records, contract):
    if not manifest:
        raise ValueError("manifest must contain at least one intended unit")
    if not isinstance(contract, Contract):
        raise ValueError("contract must be a Contract")
    if not isinstance(contract.allow_supersede_scored, bool):
        raise ValueError("allow_supersede_scored must be a bool")
    for unit in manifest:
        if not isinstance(unit, ManifestUnit):
            raise ValueError("manifest entries must be ManifestUnit")
        if not isinstance(unit.unit_id, str) or not unit.unit_id:
            raise ValueError("unit_id must be a nonempty string")
        if not isinstance(unit.slot, int) or isinstance(unit.slot, bool) or unit.slot < 1:
            raise ValueError("slot must be a positive integer")
        if unit.content_hash is not None and (
                not isinstance(unit.content_hash, str) or not unit.content_hash):
            raise ValueError("content_hash must be a nonempty string when present")
        if unit.stratum is not None and (
                not isinstance(unit.stratum, str) or not unit.stratum):
            raise ValueError("stratum must be a nonempty string when present")
    keys = [u.key for u in manifest]
    if len(set(keys)) != len(keys):
        raise ValueError("manifest contains duplicate unit slots")
    for rec in records:
        if not isinstance(rec, ObservedRecord):
            raise ValueError("records must be ObservedRecord")
        if not isinstance(rec.unit_id, str) or not rec.unit_id:
            raise ValueError("unit_id must be a nonempty string")
        if not isinstance(rec.slot, int) or isinstance(rec.slot, bool) or rec.slot < 1:
            raise ValueError("slot must be a positive integer")
        for value in (rec.attempt_id, rec.supersedes, rec.content_hash, rec.scorer_id, rec.run_id):
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError("identifiers and hashes must be nonempty strings")
        if rec.status not in STATUSES:
            raise ValueError(f"unknown status: {rec.status!r}")
        if rec.status == "scored":
            if rec.score is None or isinstance(rec.score, bool) \
                    or not isinstance(rec.score, (int, float)):
                raise ValueError("scored records need a numeric score")
            if rec.score not in (0, 1):
                raise ValueError("only binary scores 0 or 1 are supported")
        elif rec.score is not None:
            raise ValueError("unscored records must not carry a score")
    if contract.reported_convention not in (None, "resolved_only", "zero_policy", "naive_rows"):
        raise ValueError("unknown reported_convention")
    if contract.reported_convention is not None and contract.reported_score is None:
        raise ValueError("reported_convention needs a reported_score")
    if contract.reported_score is not None and (
            isinstance(contract.reported_score, bool)
            or not isinstance(contract.reported_score, (int, float))
            or not _finite(contract.reported_score)):
        raise ValueError("reported_score must be a finite number")
    if isinstance(contract.tolerance, bool) \
            or not isinstance(contract.tolerance, (int, float)) \
            or not _finite(contract.tolerance) or contract.tolerance < 0 \
            or contract.tolerance >= 1:
        raise ValueError("tolerance must be finite, nonnegative and below 1")
    if contract.scorer_id is not None and (
            not isinstance(contract.scorer_id, str) or not contract.scorer_id):
        raise ValueError("scorer_id must be a nonempty string when present")


VIOLATION_FLAGS = {
    "missing",
    "extra",
    "duplicate_copy",
    "conflicting_scores",
    "hash_mismatch",
    "scorer_mismatch",
    "lineage_broken",
    "aggregate_mismatch",
}
INDETERMINATE_FLAGS = {
    "indeterminate_lineage",
    "hash_unverified",
    "scorer_unverified",
    "unresolved_status",
    "aggregate_unverified",
}


def reconcile(manifest, records, contract=None):
    """Reconcile observed records against the intended manifest."""
    contract = Contract() if contract is None else contract
    manifest = list(manifest)
    records = list(records)
    _validate(manifest, records, contract)

    by_key: dict[tuple[str, int], list[ObservedRecord]] = {}
    for rec in records:
        by_key.setdefault(rec.key, []).append(rec)
    intended = {u.key: u for u in manifest}
    extra_keys = sorted(k for k in by_key if k not in intended)
    # An attempt id names one attempt for one slot. The same attempt id
    # on two different slots is a copied or relabelled row, however
    # clean each slot looks on its own, so identity is checked across
    # the whole record set, not only within a slot.
    attempt_keys: dict[str, set] = {}
    for rec in records:
        if rec.attempt_id is not None:
            attempt_keys.setdefault(rec.attempt_id, set()).add(rec.key)
    reused_keys = {
        key for keys in attempt_keys.values() if len(keys) > 1 for key in keys
    }

    units: list[UnitReport] = []
    reasons: list[str] = []

    for unit in manifest:
        recs = by_key.get(unit.key, [])
        rep = UnitReport(unit.unit_id, unit.slot, n_records=len(recs))
        if not recs:
            rep.flags.append("missing")
            units.append(rep)
            continue

        # Identity: records sharing an attempt id must be exact copies.
        def identity(rec):
            return (rec.status, rec.score, rec.content_hash, rec.scorer_id, rec.supersedes)

        by_attempt: dict[str, list[ObservedRecord]] = {}
        for rec in recs:
            if rec.attempt_id is not None:
                by_attempt.setdefault(rec.attempt_id, []).append(rec)
        identity_conflict = False
        for group in by_attempt.values():
            if len({identity(r) for r in group}) > 1:
                identity_conflict = True
                rep.flags.append("lineage_broken")
                if len({r.score for r in group if r.status == "scored"}) > 1:
                    rep.flags.append("conflicting_scores")

        # Lineage graph cycle detection over attempt ids.
        edges = {
            r.attempt_id: r.supersedes
            for r in recs
            if r.attempt_id is not None and r.supersedes is not None
        }
        for start in edges:
            seen, node = set(), start
            while node in edges:
                if node in seen:
                    rep.flags.append("lineage_broken")
                    break
                seen.add(node)
                node = edges[node]

        # A successor is authorized only if it names one unambiguous
        # attempt for the same slot whose status may be superseded.
        # The predecessor content hash and scorer are not compared
        # with the successor: only the terminal scored record carries
        # provenance evidence, and a superseded attempt contributes
        # nothing to the score.
        # Failed and interrupted attempts may be superseded. Scored
        # attempts need explicit contract allowance. Skipped and
        # unscored attempts may not be silently replaced.
        superseded: set[int] = set()
        for rec in recs:
            if rec.supersedes is None:
                continue
            targets = [i for i, r in enumerate(recs) if r.attempt_id == rec.supersedes]
            if not targets or rec.attempt_id is None or rec.attempt_id == rec.supersedes:
                rep.flags.append("lineage_broken")
                continue
            if len({identity(recs[i]) for i in targets}) > 1:
                rep.flags.append("lineage_broken")
                continue
            status = recs[targets[0]].status
            eligible = status in ("failed", "interrupted") or (
                status == "scored" and contract.allow_supersede_scored
            )
            if not eligible:
                rep.flags.append("lineage_broken")
            else:
                superseded.update(targets)

        terminal = [r for i, r in enumerate(recs) if i not in superseded]
        scored = [r for r in terminal if r.status == "scored"]
        rep.n_terminal_scored = len(scored)
        non_scored_terminal = [r for r in terminal if r.status != "scored"]
        if non_scored_terminal and scored:
            # Any unexplained terminal attempt beside a scored one leaves
            # the lineage unproven, even if other links are authorized.
            rep.flags.append("indeterminate_lineage")
        if non_scored_terminal and not scored:
            rep.flags.append("unresolved_status")

        # Exact copies of one attempt are duplicate counting evidence.
        seen_attempts: dict[str, int] = {}
        for rec in scored:
            if rec.attempt_id is not None:
                seen_attempts[rec.attempt_id] = seen_attempts.get(rec.attempt_id, 0) + 1
        if any(c > 1 for c in seen_attempts.values()):
            rep.flags.append("duplicate_copy")

        distinct_attempts = {r.attempt_id for r in scored}
        candidate = None
        if len(scored) == 1:
            candidate = scored[0]
        elif len(scored) > 1:
            scores = {r.score for r in scored}
            if (
                len(distinct_attempts) == 1
                and None not in distinct_attempts
                and not identity_conflict
                and len({identity(r) for r in scored}) == 1
            ):
                candidate = scored[0]  # exact copies, flagged above
            elif len(scores) > 1:
                rep.flags.append("conflicting_scores")
                rep.flags.append("indeterminate_lineage")
            else:
                # Same score from distinct or unknown attempts is not proof
                # of one contribution. It may be two repetitions in one slot.
                rep.flags.append("indeterminate_lineage")

        for rec in scored:
            if unit.content_hash is not None and rec.content_hash is not None \
                    and unit.content_hash != rec.content_hash:
                rep.flags.append("hash_mismatch")
            if contract.scorer_id is not None and rec.scorer_id is not None \
                    and rec.scorer_id != contract.scorer_id:
                rep.flags.append("scorer_mismatch")
        if candidate is not None and candidate.attempt_id is None:
            # Lineage cannot be shown for an unnamed attempt, so a
            # single scored record without an attempt id is
            # indeterminate, never verified.
            rep.flags.append("indeterminate_lineage")
        if candidate is not None and "indeterminate_lineage" not in rep.flags:
            if unit.content_hash is None or candidate.content_hash is None:
                rep.flags.append("hash_unverified")
            if contract.scorer_id is None or candidate.scorer_id is None:
                rep.flags.append("scorer_unverified")
            if not ({"hash_mismatch", "scorer_mismatch", "lineage_broken"} & set(rep.flags)):
                rep.resolved_score = float(candidate.score)
        if unit.key in reused_keys:
            rep.flags.append("duplicate_copy")
            rep.flags.append("lineage_broken")
            rep.resolved_score = None
        rep.flags = sorted(set(rep.flags))
        units.append(rep)

    n = len(manifest)
    resolved = [u for u in units if u.resolved]
    k = len(resolved)
    successes = sum(u.resolved_score for u in resolved)
    unresolved = n - k
    resolved_only = successes / k if k else None
    bound_low = successes / n
    bound_high = (successes + unresolved) / n
    scored_rows = [r.score for r in records if r.status == "scored"]
    scored_keys = [r.key for r in records if r.status == "scored"]
    naive = sum(scored_rows) / len(scored_rows) if scored_rows else None

    aggregate_status = "not_reported"
    aggregate_flag = None
    if contract.reported_score is not None:
        expected = {
            "resolved_only": resolved_only,
            "zero_policy": bound_low,
            "naive_rows": naive,
        }.get(contract.reported_convention)
        if contract.reported_convention is None:
            if k == n and not extra_keys and not any(u.flags for u in units) \
                    and abs(contract.reported_score - bound_low) <= contract.tolerance:
                aggregate_status = "verified"
            elif not (bound_low - contract.tolerance <= contract.reported_score <= bound_high + contract.tolerance):
                aggregate_status = "mismatch"
                aggregate_flag = "aggregate_mismatch"
            else:
                aggregate_status = "unverified"
                aggregate_flag = "aggregate_unverified"
        elif contract.reported_convention in ("resolved_only", "zero_policy") \
                and any("indeterminate_lineage" in u.flags for u in units) \
                and bound_low - contract.tolerance \
                <= contract.reported_score \
                <= bound_high + contract.tolerance:
            aggregate_status = "unverified"
            aggregate_flag = "aggregate_unverified"
        elif expected is None and contract.reported_convention in (
                "resolved_only", "zero_policy") \
                and bound_low - contract.tolerance \
                <= contract.reported_score \
                <= bound_high + contract.tolerance:
            aggregate_status = "unverified"
            aggregate_flag = "aggregate_unverified"
        elif expected is None or abs(contract.reported_score - expected) > contract.tolerance:
            aggregate_status = "mismatch"
            aggregate_flag = "aggregate_mismatch"
        elif contract.reported_convention == "naive_rows" and (
            any(key not in intended for key in scored_keys)
            or len(scored_keys) != len(set(scored_keys))
        ):
            # The reported number demonstrably counted rows, not units.
            aggregate_status = "counted_rows_not_units"
            aggregate_flag = "aggregate_mismatch"
        else:
            aggregate_status = "verified"

    all_flags = {f for u in units for f in u.flags}
    if extra_keys:
        all_flags.add("extra")
    if aggregate_flag:
        all_flags.add(aggregate_flag)

    if all_flags & VIOLATION_FLAGS:
        verdict = Verdict.VIOLATED
    elif all_flags & INDETERMINATE_FLAGS or k < n:
        verdict = Verdict.INDETERMINATE
    else:
        verdict = Verdict.VERIFIED

    for flag in sorted(all_flags):
        reasons.append(flag)
    if verdict is Verdict.VERIFIED:
        reasons.append("every intended slot resolved exactly once with matching content and scorer")

    return Report(
        verdict=verdict,
        units=units,
        extra_keys=extra_keys,
        n_intended=n,
        n_resolved=k,
        successes=successes,
        coverage=k / n,
        resolved_only_score=resolved_only,
        bound_low=bound_low,
        bound_high=bound_high,
        naive_row_score=naive,
        aggregate_status=aggregate_status,
        reasons=reasons,
        aggregate_flag=aggregate_flag,
        reported_score=contract.reported_score,
        reported_convention=contract.reported_convention,
        tolerance=contract.tolerance,
    )
