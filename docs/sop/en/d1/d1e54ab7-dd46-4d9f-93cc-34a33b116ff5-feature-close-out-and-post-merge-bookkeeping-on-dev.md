---
classification: null
created: '2026-12-28T10:08:06.450+01:00'
id: d1e54ab7-dd46-4d9f-93cc-34a33b116ff5
status: active
type: sop
updated: '2026-12-28T11:04:42.572+01:00'
version: 1.1.0
---

# Feature close-out and post-merge bookkeeping on dev

## Purpose

This procedure defines how to record a merged feature PR on `dev`: verify the merge-commit merge, update the feature plan (`.specmgr/feat/<id>/README.md`) through the specmgr MCP tools with a dated Current Status paragraph and an Updates entry, decide between a full closeout (`status: done`) and a mid-feature record, and land the record as a close-out pull request that the owner merges. It exists so that every merged feature leaves `dev` with a parseable, current plan record, consistent with the branch model (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`): every change reaches `dev` by pull request with a merge commit, and nobody pushes to `dev` directly.

## Scope

This SOP covers: verifying the merge (state `MERGED`, the merge commit on `dev`); classifying the bookkeeping kind (closeout vs. mid-feature record), including the handover criterion; the plan edits (status via `set_status`, Current Status and Updates via `edit`, linked TSK/QA statuses); the plan validation; the gates; the close-out pull request; and the post-merge issue closure and report.

It does not cover: merging the pull request itself (an owner action); the release flow (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`); feature implementation or review; branch or worktree cleanup (a user decision); creating the feature plan itself; and changelog curation, which the release flow owns (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`, step 3) — the close-out record carries no `[Unreleased]` entry, because a plan record is not user-facing and the feature's user-facing changes already carry their entries from the merge PRs (`CONTRIBUTING.md`, section 5).

## Definitions

- A bookkeeping commit is the commit on the close-out branch that records a merged feature PR in its plan README (and, for a closeout, flips the plan's `status` to `done`).
- A merge commit is the commit a pull request merge creates on `dev`. Every GraphMgr merge is a merge commit. Do not use squash or rebase commits.
- A closeout is the bookkeeping kind for a finished feature: the plan shows a tick or a formal handover (a recorded reason and a tracking issue) for every task; no deferred phase remains untracked; the plan's `status` moves to `done`.
- A mid-feature record is the bookkeeping kind for a shipped slice: deferred phases remain; the plan's `status` is unchanged.
- The plan README is `.specmgr/feat/<id>/README.md`, the single plan-plus-progress artifact per feature folder. Its record sections are `## Progress` with `### Current Status` (paragraphs beginning `**As of <date time>**`, newest first) and `### Updates` (entries `#### <ISO8601 timestamp> - <title>`, newest first), plus `### Related PRs / Commits`.
- A close-out PR is the pull request that carries the bookkeeping commit into `dev`.

## Roles and Responsibilities

### Accountable

The user (dfch) is accountable: they merge the close-out PR, direct the bookkeeping, and own the rules that an agent never merges a pull request and never pushes to `dev` directly.

### Responsible

- The directed agent session performs Steps 1 to 8 and opens the close-out PR.

### Support

- The feature's orchestrator session, if still running, supplies the merge commit, the PR number, and the pre-merge verification evidence.

### Informed

- Step 8 informs the user of the `dev` tip, the merge commit, the plan lint outcome, the status result, what remains deferred, and the issue closure.
- The plan's dated Updates entry informs other in-flight feature sessions.

## Safety and Precautions

Stop and report, do not guess, when: the PR is not `MERGED` or the merge commit is not an ancestor of `origin/dev`; a plan anchor (Current Status, Updates, a task line) is missing (another session edited the plan concurrently); or the plan fails `specmgr lint` after the edit. Dated records are history: prepend new Current Status paragraphs and Updates entries, never edit existing ones. Every list item and paragraph in the plan is a single physical line (no soft wraps). Never `git add -A` and never commit a local-only session artifact (for example the git-ignored `session-first-conversation-*.md`). Never modify `docs/history/` (the verbatim record). Do not restructure the `[Unreleased]` section of `CHANGELOG.md` or edit its entries (`CONTRIBUTING.md`, section 5); the release flow curates them (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`, step 3). Edit documents only through the specmgr MCP tools (`edit`, `update`, `set_status`): the tools manage the ids, frontmatter and `updated` timestamps, and hand edits break them (`AGENTS.md`). Do not set `status` to `done` while any task is unticked without a recorded handover (case: feat-25's Task 160.130 and ACC-007 handed over to GitHub issue #40). The close-out PR is subject to all required checks like every other pull request; a red or missing required check blocks the merge even through `--admin`.

## Procedure

### Step 1: Verify the merge

Run `gh pr view <N> --json state,mergedAt,mergeCommit`: `state` must be `MERGED`; record the merge commit `H`. Run `git fetch origin dev` and `git merge-base --is-ancestor H origin/dev`; it must succeed. (There is no tree-identity check against a squash hash: GraphMgr merges are merge commits.)

### Step 2: Classify the bookkeeping kind

Read the plan's Task List: the plan is a closeout when every task shows a tick or a formal handover (a recorded reason and a tracking issue); deferred phases without a handover make it a mid-feature record. Record the classification basis in the Updates entry.

### Step 3: Create the close-out branch

From the current `dev` tip (`git checkout dev`, `git pull --ff-only origin dev`), create a short-lived branch, for example `docs/feat-<id>-closeout`. (A new branch from `dev` is the default, as for the back-merge of SOP `976e3a47-e729-4f01-9ded-fa5ffa322640` step 8; case: feat-25 carried its close-out on the feature branch itself while that branch still existed.)

### Step 4: Edit the plan through the specmgr tools

- `set_status` (type `feat`): for a closeout set `status` to `done` (legal per the feat state machine, for example `review -> done` or `progress -> done`); for a mid-feature record leave it unchanged.
- `edit` (type `feat`): prepend the record paragraph to `### Current Status` (newest first; existing paragraphs stay). The closeout paragraph begins `**As of <date time> (final)**` and states that the feature is done (status `done`), that the owner merged PR #`<N>` into `dev` as merge commit `<H>`, that the feature meets its acceptance criteria, the handed-over or deferred items with their tracking issues, and the pointer that the historical record lives in the dated Updates entries. The mid-feature paragraph carries the date marker, the merge facts (PR, merge commit, date, what landed) and the next action.
- Prepend one dated Updates entry (newest first, `#### <ISO8601 local timestamp> - <title>`): closeout title `Closeout: PR #<N> merged to dev, status <x> -> done, issue #<M> closed`; mid-feature title `Phase <NNN> merged to dev (PR #<N>, merge <H>): <what landed>; <what remains> deferred`. The body is the empirical record: verification facts, what landed, what remains.
- Tick the final tasks with a completion note; link the PRs in `### Related PRs / Commits`; set the linked TSKs and QAs to `done` via `set_status` (case: the close-out of feat-22 set its TSK `066a53fa-5f53-4b60-9476-a990cf646b0d` to `done` and noted the outcome on the item's line in the TSK).

### Step 5: Validate the plan

Run `uvx --quiet --from "biz-dfch-specmgr[mcp]==<SPECMGR_VERSION from tools/versions.env>" specmgr lint .specmgr/feat/<id>/README.md` (pass files, not directories; `AGENTS.md`). Exit 0 with no findings.

### Step 6: Gates and commit

Run `just validate` (every tracked document) and `just commit-check` (default `origin/dev..HEAD`); add `just reuse-lint` only if the branch adds files (normally it does not). Stage the plan file(s) only. Commit message (Conventional Commits 1.0.0): closeout `docs: close out <feat-id> to done (PR #<N> merged[, issue #<M> closed])`; mid-feature `docs(<feat-id>): record Phase <NNN> merge to dev (PR #<N>); <what remains> deferred`.

### Step 7: Open the close-out PR and let the owner merge it

Push the branch and open a pull request into `dev` (merge commit; never squash). All required checks run on the pull request. The owner merges: for the owner's own pull request `gh pr merge <n> --merge --admin` (or the bypass checkbox in the web UI); a red or missing required check still blocks it. The agent never merges.

### Step 8: Close the issue and report

After the merge, close the linked GitHub issue (case: the orchestrator closed feat-25's issue #25 after the merge of the close-out PR). Report the `dev` tip, the merge commit, the plan lint outcome, the status result, what remains deferred, and the issue closure; branch and worktree cleanup is the user's call.

## Related Artifacts

### Sops

- SOP 976e3a47-e729-4f01-9ded-fa5ffa322640: Release: Branch Model and Release Procedure (the branch model this SOP's close-out PR follows: merge commits, pull-request-only changes to `dev`).

## More Information

Relationship to the sibling repository: the post-merge-bookkeeping procedure of the SpecMgr project (document id 1e6d965c-5c24-4337-9a3b-830f4c30d5d6 in biz.dfch.SpecMgr) is the model of this procedure, but two of its mechanics are SpecMgr-specific and this SOP inverts them: that project verifies a squash merge and lands bookkeeping by a delegated direct push to `dev`, while GraphMgr forbids both squash merges and direct pushes (the rulesets in `.specmgr/feat/feat-25-ci-foundation/branch-protection.md`: "Every change goes through a pull request; nobody can push directly"), so this SOP verifies a merge commit and lands the record as a close-out PR. The release-precheck feat-closeout gate of the sibling project has no counterpart here: releases are manual (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`).

Execution precedents: FEAT feat-25-ci-foundation (close-out PR #39, merge `0b93b40b`; Task 170.100: the agent set the status and linked the PRs, and the orchestrator closed issue #25 after the merge; the owner handed Task 160.130 and ACC-007 over to issue #40) and FEAT feat-22-spec-followup (close-out `0b0720465`; the close-out set the linked TSK `066a53fa-5f53-4b60-9476-a990cf646b0d` to `done` and noted the outcomes on the item's line in the TSK).

## Updates

### 2026-12-28 11:04:30.601+01:00 - Activated

The user activated this SOP (`draft -> approved -> active`; the SOP state machine has no direct `draft -> active` transition), owner decision of 2026-12-28, after the review of its creation (PR #44, merge `8d81af666`). It is binding for every feature close-out on `dev`.

### 2026-12-28 10:07:13.671+01:00 - Created

Created from the close-out practice of feat-22 (`0b0720465`) and feat-25 (PR #39, merge `0b93b40b`), adapted from the sibling repository's post-merge-bookkeeping procedure (document id 1e6d965c-5c24-4337-9a3b-830f4c30d5d6 in biz.dfch.SpecMgr) to GraphMgr's merge-commit and close-out-PR branch model. Status `draft`; activation is an owner decision.
