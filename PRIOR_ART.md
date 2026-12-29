# Prior art record

Checked 2026-12-25 against primary sources. This file records what
already exists, what was verified, and why this local package was
renamed on 2026-12-26. It must not be released under its former
name, evalledger.

## Blocking collision: evalledger on PyPI

evalledger 0.1.0 was published on PyPI on 2026-12-08, from the
DipPansuriya/evalledger repository. Its stated scope is manifest backed
accounting for a fixed population and an explicitly selected binary
metric, with a typed ledger, fail closed reconciliation, Inspect and
lm-eval adapters, and ten deterministic accounting scenarios.
Source: https://pypi.org/project/evalledger/0.1.0/

The collision is substantive, not only nominal. The general idea of
manifest versus observed reconciliation for binary evaluation scores is
already implemented and released under this exact name. Release of this
package under the name evalledger is blocked. The rename to
evallineage alone does not
create novelty. The only defensible narrow ground found is attempt
lineage authorization, scorer and content provenance binding, aggregate
convention checking, and an explicit indeterminate verdict when the
evidence cannot establish exactly once counting. The PyPI package
states that authoritative retry lineage selection is left to an
external lineage aware process.

## Inspect PR 7174: verified real

UKGovernmentBEIS/inspect_ai pull request 7174, titled "fix: retries of
a shuffled, limited eval rerun the original samples", is real and was
merged for Inspect 0.3.296 on 2026-12-08. The bug: a shuffled and
limited evaluation could select a different population on retry while
still reporting success. The fix restores the originally selected
sample ids during retry.
Source: https://github.com/UKGovernmentBEIS/inspect_ai/pull/7174

Related open Inspect issues verified the same day: issue 7528, where
resuming a killed evaluation replaces the model answer with the grader
reply, and issue 7462, where retry and score append do not check that a
reused score came from the same scorer.
Sources: https://github.com/UKGovernmentBEIS/inspect_ai/issues/7528
and https://github.com/UKGovernmentBEIS/inspect_ai/issues/7462

## Rollout Cards: verified real

Rollout Cards: A Reproducibility Standard for Agent Research, by
Charlie Masters, Ziyuan Liu and Stefano V. Albrecht, arXiv:2605.12131,
submitted 2026-05-12. It proposes publication bundles that preserve
rollout records and declare views, reporting rules and drops manifests.
Changing only the reporting rule moved reported scores by up to 20.9
absolute percentage points in their regrading study. That number
concerns reporting rules. It is not a measured impact of duplicate
counting and must not be cited as one.
Source: https://arxiv.org/abs/2605.12131

## AgentEval: verified real, crowded name

AgentEval: Evidence-Bounded Assessment of Stateful Agents, by Ruiqi
Gao, arXiv:2610.21177, submitted 2026-10-15. It carries a contract
bound assessment record through execution, evidence capture and report
qualification for stateful agents. That is evidence integrity inside an
episode, not population membership across retries. Other unrelated
papers also use the name AgentEval, so the name identifies nothing by
itself.
Source: https://arxiv.org/abs/2610.21177

## evaltable: additional competitor

vipul21435/evaltable reads harness result files into one per item
table and checks runs for differences that make scores incomparable,
including item sets, duplicates, errors and sample counts, with
reference item lists and denominator conventions. Created 2026-11-13,
MIT licensed, no releases at check time.
Source: https://github.com/vipul21435/evaltable

## Consequence

No novelty claim is made for manifest reconciliation in general.
The narrow ground above is the whole claim. One Inspect AI log
check with injected duplicates is included in 0.1.0
(benchmark/harness_repro_inspect.py).

## Dec 27, 2026 rename record

The rename to evallineage was applied Dec 26, 2026. PyPI JSON
API Dec 26, 2026 night returned 404 for evallineage and for
evalprovenance, lineageaudit, attemptlineage, evalattemptaudit,
exactlyonceeval, and evalcountcheck; 404 means no distribution
found, absence is not proof of availability. Recheck at release.

## Dec 29, 2026 recheck

Rechecked 2026-12-29 before any release decision. PyPI has no
distribution named evallineage (pip index: no matching
distribution; absence is not proof of availability, recheck at
release). evalledger 0.1.0 remains the only version of the
colliding package. Web search found no exact name software hit
for evallineage and no tool covering attempt lineage
authorization with an indeterminate verdict; the closest name
match, MindSpore's EvalLineage callback, records training
lineage and does not reconcile evaluation membership. Exact
phrase searches for this package's description and flag names
returned no match. This is a knockout check, not a legal
trademark clearance and not a priority claim.
