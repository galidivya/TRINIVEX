# TRINIVEX — Jury improvement upgrade

## Installation
This full-project distribution already contains the upgrade. No patch installer is required.
Use the Windows PowerShell commands in README.md; a new local SQLite database is created automatically.
Keep any previous database backed up privately.

## Improvements
- **Assessment integrity:** cryptographically randomized option order per newly delivered question; server-side remapping;
  stable order across refresh and topic switches. Canonical question keys and prior response records are not rewritten.
  A stale token or an old pending delivery from before the upgrade cannot submit until resumed.
- **Privacy:** public registration is student-only; demo educator and educator analytics are limited to an authorized roster.
  Existing demo identities are explicitly recognized by their seeded names and emails. Local server operators can provision
  real educators and assign specific registered students using `python backend/manage_educator.py --email teacher@example.com
  --name "Teacher Name" --assign student@example.com` from the project root with the backend environment active.
  This is a local MVP, not a production authentication or security certification.
- **Question diversity:** 22 curated transfer items added idempotently: one Easy item for each concept and two extra Derivatives
  items (Medium, Hard). 142 items total on a fresh database. Existing questions remain unchanged.
- **LOKI:** prioritize fresh recovery items including the target misconception's distractor when available; resolve only the
  targeted misconception after two distinct correct recovery items, at least one probing that misconception. Unconfirmed
  diagnoses stay open. The Targeted Review action reopens a selected unresolved diagnosis without changing unrelated mastery.
  Some concepts have limited targeted coverage; the system keeps those diagnoses open rather than pretending to verify them.
- **STRANGE/STARK:** conservative question-level guess/slip calibration from other learners' first responses, separating demo
  and real cohorts. Require at least six high-mastery and six low-mastery observations; shrink toward prior probabilities.
  Sparse items use concept priors explicitly. The answer update uses the item parameters frozen in the delivery trace.
  These are model-based estimates, not psychometrically calibrated real-world item parameters yet.
- **Evidence:** STUDENT-held-out prediction benchmark on the STARK screen and a fixed-budget Easy-tier diagnostic replay
  comparing STRANGE ranking against random eligible selection on the STRANGE screen. Raw metric values are computed at startup,
  not hardcoded. Both tests use labelled synthetic historical demonstration data, which is not proof of real learner outcomes.
  No accuracy superiority is claimed. Neither benchmark evaluates the entire learning/remediation sequence.
- Run automated integration tests from the root: `python tests/test_adaptive.py` with backend dependencies installed.
  Recompute the benchmarks: `python backend/diagnostic_evaluation.py` (start server at least once first).
- Legacy demonstration EIG logs were approximate and should not be used as proof of algorithm superiority; the comparative replay
  uses the actual ranking function. Expert content review, real-student pilot, and more complete access-hardening remain future work.

## Jury statement
"We randomize delivery choices on the server; every distractor retains its diagnostic meaning.
We evaluate the prediction model and selection policy against honest baselines. In the synthetic replay,
STRANGE reduced more uncertainty than random selection, while held-out accuracy did not outperform random.
Our evidence is transparent and guides future model improvement."
