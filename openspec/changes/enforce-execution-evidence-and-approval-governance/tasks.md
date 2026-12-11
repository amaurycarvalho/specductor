# Tasks

## 1. Evidence

- [ ] 1.1 Define evidence references and correlation with execution, attempt, operation, and runtime report; verify invalid evidence is rejected.
- [ ] 1.2 Require valid evidence for successful and failed terminal outcomes; verify terminal reports without evidence are rejected.
- [ ] 1.3 Persist and expose evidence references with the execution outcome.

## 2. State and rejection

- [ ] 2.1 Persist the received state and add the post-authorization runtime rejection path; verify a rejected execution does not remain stranded.
- [ ] 2.2 Add tests for rejection after dispatch and for the received-to-failure path.

## 3. Approval governance

- [ ] 3.1 Enforce approval binding to execution, attempt, and governed operation; verify an operation requiring approval cannot proceed without a granted approval.
- [ ] 3.2 Reject self-approval, replayed decisions, fabricated or uncorrelated decisions, and decisions for terminal executions; verify the approval remains unchanged.
- [ ] 3.3 Correct audit correlation and entity typing for approval, eligibility, and denial records; verify each record carries the execution correlation identifier where applicable.
- [ ] 3.4 Implement the authorized approval/clarification response path through the orchestration interface; verify a runtime request remains pending rather than becoming an approval and only the persisted human decision is returned.

## 4. Verification

- [ ] 4.1 Add unit and PostgreSQL tests for valid and invalid terminal evidence, rejection paths, approval lifecycle, self-approval, replay, correlation, and terminal-execution decisions.
- [ ] 4.2 Run strict OpenSpec validation for this change.
