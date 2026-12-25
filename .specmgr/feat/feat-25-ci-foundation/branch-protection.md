# Branch Protection and Repository Settings

This document holds the procedure and the target state for the GitHub settings of feat-25-ci-foundation (REQ-010 to
REQ-012, REQ-014, ACC-006 to ACC-008, ACC-010). It is plain Markdown, not a specmgr document. `REUSE.toml` covers it
(`.specmgr/**`). The branch model and the release procedure that these settings protect are in the SOP "Release: Branch
Model and Release Procedure" (owner decisions of 2026-12-24, Phase 157). Phase 158 hardened the target for more than one
contributor (owner decisions of 2026-12-24, Phase 158): every control holds regardless of who opens a pull request.
Phase 159 (the second review, owner decisions of 2026-12-25) added the ruleset `release-branches-create`, moved
`check-branch-flow` to `pull_request_target` with the current pull request read from the REST API, replaced the
inferred bypass scope by the evidence of a probe repository, and states the limits of the controls ("The limits of
the controls").

## Who does what

- The owner (`dfch`, today the only collaborator, role admin) approves each change before it is made. Nothing in this
  document is applied without that approval.
- After the approval, the agent or the owner runs the commands. Each command needs admin rights on
  `dfch/biz.dfch.GraphMgr`.
- For each change, the GET output before and after the change goes to the plan's Updates (REQ-012).
- The agents that wrote this document ran GET calls only.

The tasks: 160.110 (settings, and the `dev`, `release/*`, `release-branches-create` and tag rulesets), 160.120 (the
throwaway pull requests), 160.130 (the `main` rulesets, at the first release).

## The applied state (2026-12-24 to 2026-12-25)

Applied by the orchestrator with the owner's approval (REQ-012); the GET output before and after is in the plan's
Updates (2026-12-24 23:55, 2026-12-25 01:15, 2026-12-25 07:34 and the "Closed" entry of 2026-12-25 08:12).

| Step | Applied (+01:00) | Result |
|---|---|---|
| 2a, 2b, 2d, 2e | 2026-12-24 23:16 to 23:18 | the values of "Repository settings" |
| 2c | 2026-12-25 00:28 (after an HTTP 422 on 2026-12-24 23:18) | `configured`, `["actions","csharp","python"]`, `default`; first analysis run 51686367153, 0 results per language |
| 2f | 2026-12-25 01:50 | Actions policy id 40467 `branch-flow-pull-request-target`, `active`; verified by the throwaway PR #37 (Branch flow run 51696969903, event `pull_request_target`, success) |
| 3, 3b, 3c | 2026-12-25 07:29 (before: 0 rulesets) | `dev-checks` 30482521, `dev-review` 30482523, `release-checks` 30482525, `release-review` 30482526, `release-branches-create` 30482527, `release-tags` 30482528, `release-tags-create` 30482530; all `active` |
| 4 (Task 160.120) | 2026-12-25 07:32 (part A) and 07:49 (part B); done | negative case: throwaway PR #38 (`commit-check` red), `gh pr merge --merge --admin` rejected; positive case: PR #39 (head `bcdfcdcc3`, 20 of 20 checks green, `check-branch-flow` from `pull_request_target`, run 51741430155), normal merge blocked (`BLOCKED`, `REVIEW_REQUIRED`), merged by the owner with `gh pr merge --merge --admin` as `0b93b40b2` |
| 5 | open; tracked in GitHub issue #40 (Task 160.130, handed over to the first release, owner decision of 2026-12-25) | `main-checks`, `main-review` |

The bodies of step 3 were built with the commands of this document, without a change. The GET of each ruleset by id
equals its body, with two differences that GitHub makes on the server:

- (i) The `pull_request` rule of `dev-checks`, `dev-review`, `release-checks` and `release-review` has
  `require_extra_approval_for_unattributed_changes` true, which the bodies do not send (a server default; the rulesets
  of SpecMgrDemo have it too). GitHub docs, "Available rules for rulesets", section "Additional approval for
  unattributed Copilot pull requests" (public preview,
  <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets>):
  the setting is on by default for new and existing rulesets; when Copilot opens a pull request that is not
  attributed to a person, the ruleset requires one more approval than configured; "This setting has no effect if the
  ruleset requires zero approvals." REST reference "Rules for repositories"
  (<https://docs.github.com/en/rest/repos/rules?apiVersion=2022-11-28>): "When Copilot opens a pull request without a
  human collaborator, require one more approving review ... if a non-zero approval count is required." For this
  repository: no effect on the `*-checks` rulesets (0 approvals); on the `*-review` rulesets an unattributed Copilot
  pull request needs 2 approvals instead of 1. The admin's own pull requests are attributed to a person and are not
  affected, and the admin merges them through the bypass of the review ruleset as before. A later PUT must keep the
  field (read, modify, PUT keeps it, because it copies `rules` from the GET).
- (ii) `release-tags`: the `update` rule is stored with `parameters` null instead of `update_allows_fetch_and_merge`
  false. false is the default, so the rule is equivalent.

`rules/branches/dev` after step 3: `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`,
`code_scanning` (30482521) and `pull_request` (30482523).

## The before state (read on 2026-12-23 21:00 +01:00, GET only)

| Call | Result |
|---|---|
| `gh api repos/dfch/biz.dfch.GraphMgr` | public; default branch `dev`; `allow_merge_commit` true, `allow_squash_merge` true, `allow_rebase_merge` true; `allow_auto_merge` false; `allow_update_branch` false; `delete_branch_on_merge` false; `security_and_analysis`: `secret_scanning` and `secret_scanning_push_protection` enabled, `dependabot_security_updates`, `secret_scanning_non_provider_patterns` and `secret_scanning_validity_checks` disabled |
| `.../rulesets` | `[]` (no ruleset) |
| `.../rules/branches/dev` | `[]` |
| `.../branches/dev/protection`, `.../branches/main/protection` | 404 "Branch not protected" (no classic protection) |
| `.../actions/permissions` | `enabled` true, `allowed_actions` `all`, `sha_pinning_required` false |
| `.../actions/permissions/selected-actions` | 409 "All actions and workflows are allowed on this repository" |
| `.../actions/permissions/workflow` | `default_workflow_permissions` `read`, `can_approve_pull_request_reviews` false |
| `.../actions/permissions/fork-pr-contributor-approval` | `approval_policy` `first_time_contributors` (read on 2026-12-24 21:27 +01:00) |
| `.../code-scanning/default-setup` | `state` `not-configured`, `languages` `["python"]` (detected), `query_suite` `default`, `threat_model` `remote` |
| `.../code-scanning/analyses` | 404 "no analysis found" |
| `.../vulnerability-alerts` | 404 (Dependabot alerts off) |
| `.../automated-security-fixes` | `enabled` false |
| `.../collaborators` | `dfch`, `admin` (the only one) |
| `.../actions/runs` | `total_count` 0 (no workflow has run yet) |
| branches | `dev` at `a6d1d73`, `main` at `2e39694` ("Initial commit", an ancestor of `dev`; 108 commits behind) |

A second read on 2026-12-24 21:27 +01:00 (GET only) found the same values for the repository merge settings,
`allow_update_branch`, `delete_branch_on_merge`, `.../rulesets` (`[]`), `.../actions/permissions`,
`.../vulnerability-alerts` (404), `.../automated-security-fixes` (`enabled` false), the CodeQL default setup and the
collaborators.

## The target state

### Rulesets

Nine rulesets. Each protected branch target (`dev`, `main`, `release/*`) has two rulesets (owner decision 4 of
Phase 158, which supersedes Q5):

- **`<name>-checks`**, with **no bypass actors**: the rules that nobody may skip, the admin included.
- **`<name>-review`**, with the admin role as the only bypass actor, in mode `pull_request`: the required review.

The branch ruleset `release-branches-create` allows only the admin to create a `release/*` branch (owner decision G2
of 2026-12-25, Phase 159; the same pattern as the tags). The two tag rulesets: `release-tags` makes the release tags
immutable for everyone, and `release-tags-create` allows only the admin to create them (owner decision 5 of
Phase 158).

| Ruleset | `target` | `conditions.ref_name.include` | `bypass_actors` | Rules |
|---|---|---|---|---|
| `dev-checks` | `branch` | `["~DEFAULT_BRANCH"]` | none | `deletion`, `non_fast_forward`, `pull_request` (0 approvals), `required_status_checks` (strict true), `code_scanning` |
| `dev-review` | `branch` | `["~DEFAULT_BRANCH"]` | `RepositoryRole` 5 (admin), `pull_request` | `pull_request` (1 approval, code owner review) |
| `main-checks` | `branch` | `["refs/heads/main"]` | none | as `dev-checks`, but strict **false** |
| `main-review` | `branch` | `["refs/heads/main"]` | `RepositoryRole` 5 (admin), `pull_request` | as `dev-review` |
| `release-checks` | `branch` | `["refs/heads/release/**"]` | none | as `dev-checks`, with `do_not_enforce_on_create` **true** |
| `release-review` | `branch` | `["refs/heads/release/**"]` | `RepositoryRole` 5 (admin), `pull_request` | as `dev-review` |
| `release-branches-create` | `branch` | `["refs/heads/release/**"]` | `RepositoryRole` 5 (admin), **`always`** | `creation` |
| `release-tags` | `tag` | `["refs/tags/v*"]` | none | `deletion`, `update`, `non_fast_forward` |
| `release-tags-create` | `tag` | `["refs/tags/v*"]` | `RepositoryRole` 5 (admin), **`always`** | `creation` |

Every ruleset has `enforcement` `active`.

The rules of the `<name>-checks` rulesets (owner decisions Q1, Q6; decision 2 of 2026-12-24 for `strict`; decision 4
of Phase 158):

- `deletion` and `non_fast_forward`: a branch cannot be deleted or force-pushed, by anybody.
- `pull_request`: `required_approving_review_count` 0, `require_code_owner_review` false,
  `dismiss_stale_reviews_on_push` true, `require_last_push_approval` false, `required_review_thread_resolution` false,
  `allowed_merge_methods` `["merge"]` (Q1). Every change goes through a pull request; nobody can push directly.
- `required_status_checks`: the 16 checks below, each with `integration_id` 15368 (GitHub Actions).
  `strict_required_status_checks_policy` (the branch must be up to date with its base before the merge) is true on
  `dev` and `release/*` and **false on `main`** (owner decision 2 of 2026-12-24): the head of a release pull request,
  `release/x.y`, has passed all checks already, and with `strict` on `main` every release after the first would need
  a pointless merge of `main` into `release/x.y` first, because the release merge commit on `main` is on no release
  branch. `do_not_enforce_on_create` is false on `dev` and `main`, and true on `release/*`: a release branch is created
  by a push of the `dev` tip (SOP step 2), whose checks ran on `dev`; the checks must not stop the creation of the
  branch. Every later change of `release/x.y` comes through a pull request with all checks. The probe of 2026-12-25
  (Phase 159, "Evidence: the probe repository") confirmed it: the `pull_request` rule of `release-checks` does not
  stop the creation of a branch, the required checks are not enforced on the creation, and every later push needs a
  pull request with the checks, also for the admin. Who may create the branch is set by `release-branches-create`.
- `code_scanning`: tool `CodeQL`, `security_alerts_threshold` `high_or_higher`, `alerts_threshold` `none`. A pull
  request is blocked by a new CodeQL alert with security severity High or Critical. It is not a status check; GitHub
  evaluates it in the merge box.
- `release/*` only: `deletion` blocked means a release line is kept after its release (the SOP keeps
  `release/x.y` for the hotfixes of `x.y`), also when `delete_branch_on_merge` is on (see the repository settings).

The rule of the `<name>-review` rulesets (owner decision 4 of Phase 158):

- `pull_request`: `required_approving_review_count` 1, `require_code_owner_review` true,
  `dismiss_stale_reviews_on_push` true, `require_last_push_approval` false, `required_review_thread_resolution` false,
  `allowed_merge_methods` `["merge"]`. The merge methods are the same as in the checks ruleset, so that the
  intersection stays merge-only.

How the two rulesets of a branch work together (GitHub docs, read on 2026-12-24):

- **The rulesets are layered, and the most restrictive rule wins.** "About rulesets", section "About rule layering"
  (<https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets>):
  "if multiple rulesets target the same branch or tag in a repository, the rules in each of these rulesets are
  aggregated. If the same rule is defined in different ways across the aggregated rulesets, the most restrictive
  version of the rule applies." So the two `pull_request` rules of a branch act as one rule with 1 approval and a code
  owner review, and with the merge methods that both allow (`merge`).
- **A bypass skips the rules of its own ruleset only.** The same page, section "About rulesets": "When you create a
  ruleset, you can allow certain users to bypass the rules in the ruleset." The REST reference "Create a repository
  ruleset" (<https://docs.github.com/en/rest/repos/rules?apiVersion=2022-11-28#create-a-repository-ruleset>) sets
  `bypass_actors` per ruleset. The GitHub announcement "GitHub Repository Rules are now generally available"
  (2023-07-24,
  <https://github.blog/news-insights/product-news/github-repository-rules-are-now-generally-available/>) describes
  exactly this pattern: "you can write a couple of rulesets, one with a bypass list narrowly scoped", layered with
  another ruleset with an empty bypass list, so that "administrators can bypass pull requests while still requiring
  the important CodeQL checks to run". The current docs do not state the per-ruleset scope in one sentence. The probe
  of 2026-12-25 confirmed it empirically (Phase 159, "Evidence: the probe repository", G4a to G4c): the admin's own
  pull request is blocked by a normal merge (review required), is merged with `gh pr merge --merge --admin` (the
  bypass of the review ruleset), and is rejected also with `--admin` when a required check of a checks ruleset
  without bypass is missing ("Required status check "never-runs" is expected.").
- **Consequences:** nobody, the admin included, can skip the required checks, the `code_scanning` rule, the merge-only
  rule, the deletion block or the force-push block, and nobody can push directly to a protected branch. The admin can
  merge their own pull request without a second person: GitHub does not let the author approve their own pull request,
  and the admin bypasses the review ruleset with `gh pr merge <n> --merge --admin` or the bypass checkbox in the merge
  box; a merge without it is blocked (probe G4a, G4b). This is the admin's normal merge path ("For pull requests
  only": "The selected actor is now
  required to open a pull request [...] can then choose to bypass any branch protections and merge that pull
  request", "Creating rulesets for a repository",
  <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository>).
  Every other contributor needs 1 approving review, and it must come from a code owner (REST:
  `require_code_owner_review` "Require an approving review in pull requests that modify files that have a designated
  code owner"). `.github/CODEOWNERS` gives every file a code owner with its first rule, the catch-all `* @dfch` (owner
  decision of 2026-12-24, Task 158.140), so this holds for every pull request, not only for the gate-defining paths.
  Today `dfch` is the code owner and the only person with write access, so every approval comes from `dfch`.
- A required check that is broken for everybody (for example a GitHub outage) can no longer be bypassed in the merge
  box. The admin can still disable or change a ruleset (REQ-012: with the GET output before and after in Updates).
- "Nobody can skip the checks" has limits; see "The limits of the controls".

The rule of `release-branches-create` (owner decision G2 of 2026-12-25, Phase 159):

- `creation` on `refs/heads/release/**`, bypass the admin role in mode **`always`**: only the admin can create a
  `release/*` branch (SOP step 2). The mode is `always`, not `pull_request`, because a branch is created by a push or
  `POST git/refs`, not by a pull request; `exempt` is not used, so that each creation leaves a bypass entry in the
  audit log. The bypass covers only the `creation` rule of this ruleset: the admin cannot push to, force-push or
  delete a release branch (`release-checks` has no bypass actors). Probe T1, T2: the admin's creation is accepted
  with "Bypassed rule violations ... Cannot create ref due to creations being restricted". A non-admin was not
  available to the probe; the rule type is documented ("Only allow users with bypass permission to create matching
  refs.").
- The creation is not checked by a pull request (probe T5): the admin can create a release branch whose tip is a new
  commit. Therefore the push run of `commit-check` does not trust the pushed branch itself (Phase 159): it skips only
  the commits on the other protected branches, so such a commit is checked. The SOP creates the branch from the
  `dev` tip only.

The rules of the tag rulesets (rule types from the REST reference "Create a repository ruleset" and "Available rules
for rulesets", read on 2026-12-24):

- `release-tags`, **no bypass actors**:
  - `deletion`: a `v*` tag cannot be deleted.
  - `update` with `update_allows_fetch_and_merge` false: a `v*` tag cannot be moved to another commit (a tag push that
    changes the tag is an update).
  - `non_fast_forward`: a forced update of a `v*` tag is blocked as well.
- `release-tags-create`, bypass the admin role in mode **`always`**:
  - `creation` ("Only allow users with bypass permission to create matching refs."): only the admin can create a `v*`
    tag.
  - The mode is `always` because the REST reference says "`pull_request` is only applicable to branch rulesets"; a tag
    push involves no pull request. `exempt` ("rules will not be run for that actor and a bypass audit entry will not be
    created") is not used, so that each tag creation by the admin leaves a bypass entry in the audit log.
  - The bypass covers only the `creation` rule of this ruleset; `release-tags` has no bypass actors, so nobody, the
    admin included, can move or delete a `v*` tag. A tag made by mistake can be removed only after the owner disables
    `release-tags` for that change (and the SOP fixes a mistake with the next patch version instead).

Bypass: `actor_id` 5 of the type `RepositoryRole` is the admin role (2 is maintain, 4 is write). The REST docs do not
list the ids; the value is confirmed by the ruleset 30049580 of `dfch/biz.dfch.SpecMgr` (GET, `actor_id` 5,
`RepositoryRole`), and by the Terraform GitHub provider documentation.

### The 16 required checks

The check name is the job id, because the jobs have no `name:`. The 16 required checks are all 15 jobs of
`.github/workflows/ci.yml`, plus the job `check-branch-flow` of `.github/workflows/branch-flow.yml` (Phase 158). The job
`diagrams` was out of `ci.yml` from Task 158.150 until PR #30 (GitHub issue #22) was merged as `364ea7467`; Task 159.160
added it again as the 16th required check (owner decision of 2026-12-25). A required status check of a ruleset is matched by its name and its `integration_id`; the workflow that runs it does not matter, so the move of
`check-branch-flow` into its own workflow changes neither the name nor the list.

From `ci.yml`: `validate`, `commit-check`, `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`,
`secret-scan`, `reuse-lint`, `diagrams`, `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`,
`test-gates`. From `branch-flow.yml`: `check-branch-flow`.

`check-branch-flow` (Phase 157, hardened in Phase 158) enforces the rules that the rulesets cannot express: a pull
request into `main` must come from a `release/*` branch, and from this repository, not from a fork
(`pull_request.head.repo.full_name` equal to `pull_request.base.repo.full_name`). On `dev` and `release/*` it passes
every pull request, so it is required in all three checks rulesets (the same list everywhere). `branch-flow.yml` runs on
the `pull_request_target` activity types `opened`, `reopened`, `synchronize` and `edited` (Phase 159; before:
`pull_request`); GitHub sends `edited` when "the
title or body of a pull request was edited, or the base branch of a pull request was changed" (webhook reference,
`pull_request`, <https://docs.github.com/en/webhooks/webhook-events-and-payloads#pull_request>). So a pull request
whose base is changed to `main` is checked again against the new base, and only this cheap job runs again on an edit.

`check-branch-flow` and `pull_request_target` (owner decision G1 of 2026-12-25, Phase 159, both parts):

- **The current state, not the payload.** The gate takes only the pull request number and the repository from the
  event payload and reads the current pull request with `GET /repos/{owner}/{repo}/pulls/{number}` (stdlib `urllib`,
  `GITHUB_TOKEN` passed by `env:`). It checks the current `base.ref`, `head.ref`, `base.repo.full_name` and
  `head.repo.full_name`. A re-run of an old job, or a run that started before a base change, checks the pull request
  as it is now. It fails closed (exit 2) without a token, on a network error, on an answer other than HTTP 200, and
  on a pull request or push event whose payload is missing or unreadable. The local simulation `--base`/`--head`
  needs no token.
- **The workflow and the gate come from the default branch.** With `pull_request_target`, "the workflow, and any
  subsequent `actions/checkout` call that does not specify a `ref`, is taken from the base repository's default
  branch, not from the pull request" (GitHub Docs, "Securely using pull_request_target",
  <https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target>; since 2025-12-08 always
  the default branch, also for a pull request into `main` or `release/*`: GitHub Changelog 2025-11-07, "Actions
  pull_request_target and environment branch protections changes"). The events reference gives `GITHUB_SHA` "Last
  commit on default branch" and `GITHUB_REF` "Default branch"
  (<https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request_target>).
  So a pull request cannot weaken the gate that checks it, a base change is checked at once, and a fork run needs no
  approval (the approval of step 2e applies to `pull_request` runs of forks).
- **The checkout has no `ref`.** A checkout of `github.event.pull_request.base.sha` would be wrong: the workflow file
  comes from `dev`, and before the first release `main` holds only "Initial commit", without a `justfile` or gate, so
  the job would fail for every pull request into `main`. Without `ref` the checkout is the default branch, the same
  commit as the workflow file.
- **Security rules** (`branch-flow.yml`; `just check-workflows` enforces the first two for every
  `pull_request_target` workflow, with good and bad fixtures in `scripts/gates/fixtures/workflows/`):
  - no checkout of a ref or repository derived from the head of the pull request (`head.sha`, `head.ref`,
    `head.repo`, `github.head_ref`, `refs/pull/...`, `merge_commit_sha`), and no `allow-unsafe-pr-checkout`;
  - `persist-credentials: false`;
  - `permissions: contents: read` for the workflow, `contents: read` and `pull-requests: read` for the job; no secret
    other than `GITHUB_TOKEN`; no `${{ github.event.pull_request.* }}` in a `run:` line (`check-workflows` allows only
    `run: just <job id>`); the gate reads the payload file and the API as data.
  - The setup action `./.github/actions/setup` comes from the same default-branch checkout; it installs uv, just
    (and on request pre-commit and the .NET SDK) at pinned versions, and `uv run --frozen` installs the locked
    dependencies of the default branch. No code of the pull request is run. A `pull_request_target` run has only
    read access to the cache of the default branch (same GitHub Docs page), so it cannot poison the cache.
- **zizmor** reports the trigger as `dangerous-triggers` (high). `branch-flow.yml` has an inline
  `# zizmor: ignore[dangerous-triggers]` on the trigger line, with the reason; `.github/zizmor.yml` has no global
  entry, so a new `pull_request_target` workflow is reported again. `just workflow-scan`: "No findings to report.
  Good job! (1 ignored, 17 suppressed)".
- **The check run is on the head commit of the pull request.** A required status check is matched by name and
  `integration_id` (15368, GitHub Actions). A `pull_request_target` run reports its check run on the head SHA of the
  pull request, so the context `check-branch-flow` of `dev-checks`, `main-checks` and `release-checks` stays as it is.
  The GitHub docs do not state this in one sentence ("Securely using pull_request_target" lists "posting
  authenticated status checks" as a use of the event; GitHub Changelog 2023-10-26, "Requiring workflows with
  rulesets now supports the pull_request_target trigger"). Checked on 2026-12-25 with GET on a public repository:
  the `pull_request_target` run 25065836427 of `python/cpython` has the check suite 66569104174 with `head_sha`
  `dc198395...` and `head_branch` `fix-minor-typos-in-bdb-rst` (the pull request head), and its check run
  `documentation-links` (app 15368) has the same `head_sha`. Confirm it on the first pull request after the merge of
  this change (Task 160.120).
- **Precondition: an Actions event policy (step 2f; owner decision of 2026-12-25, Task 159.150).** Since 2026-12-02
  GitHub blocks `pull_request_target` by default in public repositories, "unless an applicable Actions event policy
  explicitly allows them" (GitHub Changelog 2026-11-02, "pull_request_target blocked by default December 2";
  "Securely using pull_request_target": "GitHub provides a default event policy that blocks the `pull_request_target` event in
  public repositories"). This repository is public and has no Actions policy (GET `.../actions/policies`:
  `{"total_count":0,"policies":[]}`, 2026-12-25). Without a policy that allows the event for
  `.github/workflows/branch-flow.yml`, the job never runs, so the required check `check-branch-flow` never reports
  and blocks every pull request. The owner keeps `pull_request_target` (option (a)) and approved in principle a
  repository policy that allows the event for this workflow only; it is step 2f, after the merge of PR #34 and
  before the rulesets of step 3.

### Repository settings (Q6, REQ-011, owner decisions 6 to 10 of Phase 158)

| Setting | Before | Target |
|---|---|---|
| `allow_merge_commit` / `allow_squash_merge` / `allow_rebase_merge` | true / true / true | true / false / false |
| `allow_update_branch` | false | **true** (decision 9) |
| `delete_branch_on_merge` | false | **true** (decision 10) |
| Actions `allowed_actions` | `all` | `selected` |
| Actions `sha_pinning_required` | false | true |
| Selected actions: `github_owned_allowed` | (n/a) | true |
| Selected actions: `verified_allowed` | (n/a) | false |
| Selected actions: `patterns_allowed` | (n/a) | `["astral-sh/setup-uv@*"]` |
| Fork pull request workflows: `approval_policy` | `first_time_contributors` | **`all_external_contributors`** (decision 6) |
| CodeQL default setup | `not-configured` | `configured`, languages `actions`, `csharp`, `python`, `query_suite` `default` |
| Dependabot alerts | off | on |
| Dependabot security updates | off | **on** (decision 7) |
| Actions event policy for `pull_request_target` | none (`total_count` 0) | **`branch-flow-pull-request-target`**: allowed for `.github/workflows/branch-flow.yml` only (step 2f; owner decision of 2026-12-25) |

Notes:

- The actions in `.github/`: `actions/checkout`, `actions/setup-dotnet` (GitHub-owned) and `astral-sh/setup-uv` (the
  only other one), plus the local `./.github/actions/setup`. Local actions are always allowed. `github_owned_allowed`
  covers the `actions` and `github` organizations, so it also covers `github/codeql-action` of the CodeQL default
  setup. The owner confirmed the allowed-actions values on 2026-12-24 (decision 8 of Phase 158).
- `verified_allowed` false: "verified creator" allows every action of a Marketplace verified creator, and no workflow
  needs one. Each new third-party action becomes one more entry in `patterns_allowed`, which a code owner reviews.
- `@*` in the pattern: Dependabot updates the SHA pin, so a pattern with a fixed SHA or tag would block its pull
  requests. `sha_pinning_required` still forces a full SHA in `uses:`.
- Dependabot update jobs run as GitHub-managed dynamic workflows and are not blocked by the allowed-actions policy
  (GitHub docs, "Dependabot on GitHub Actions runners").
- CodeQL language identifiers of the REST API: `actions`, `c-cpp`, `csharp`, `go`, `java-kotlin`,
  `javascript-typescript`, `python`, `ruby`, `swift`. `query_suite` is `default` or `extended`; `default` is the
  current value, and the `code_scanning` rule blocks only High and Critical alerts, so `default` is enough.
- Dependabot security updates (decision 7): Dependabot opens a pull request for a vulnerable dependency at once (the
  `cooldown` of `dependabot.yml` applies only to version updates). They need the alerts on. Their pull requests go
  through the same rulesets as every other pull request (checks, and the review by a code owner).
- Fork pull request workflows (decision 6): GitHub docs "Managing GitHub Actions settings for a repository", setting
  "Approval for running fork pull request workflows from contributors"
  (<https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository>):
  "Require approval for all external contributors" requires the approval for everybody who is not a member or owner of
  the repository. The two "first-time" options exempt a user after one merged pull request, so a minor merged change
  would be enough to run workflows later without approval. REST: `PUT
  /repos/{owner}/{repo}/actions/permissions/fork-pr-contributor-approval` with `approval_policy` one of
  `first_time_contributors_new_to_github`, `first_time_contributors`, `all_external_contributors` (answer 204), and
  `GET` on the same path (REST reference "GitHub Actions permissions",
  <https://docs.github.com/en/rest/actions/permissions?apiVersion=2022-11-28>). This setting does not cover
  `pull_request_target`, which `branch-flow.yml` uses since Phase 159; that workflow runs only the default branch's
  code.
- `allow_update_branch` (decision 9): `strict` is on for `dev` and `release/*`, so the "Update branch" button of a pull
  request merges the base into the head without a local checkout. Never use it on a pull request whose head is
  `release/x.y` (see "Points for the owner", "`strict` and merge commits").
- `delete_branch_on_merge` (decision 10): the head branch of a merged pull request is deleted, so feature branches go
  away after the merge. `release/x.y` stays: it is the head of the release pull request into `main` and of the
  back-merge into `dev`, and the `deletion` rule of `release-checks` blocks its deletion. GitHub docs "Managing the
  automatic deletion of branches"
  (<https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-the-automatic-deletion-of-branches>):
  "Branch protection rules and repository rules can also prevent branches being automatically deleted." For a pull
  request from a fork, GitHub uses the setting of the fork, not of this repository (same page).

## The order

1. The pull request of this feature is merged into `dev`, with every job green. Its runs create the
   16 check names (15 from `ci.yml`, `check-branch-flow` from `branch-flow.yml`). GitHub lists a check in the ruleset
   UI only after it ran in the last 7 days; the API accepts the name earlier, but a check that never reports blocks the
   merge.
2. Change the repository settings: merge settings with `allow_update_branch` and `delete_branch_on_merge` (2a),
   Actions (2b), CodeQL (2c), Dependabot alerts and security updates (2d), fork pull request approval (2e). Turn on
   CodeQL **before** the `code_scanning` rule: the rule needs CodeQL results for the commit and for the branch that
   the pull request updates. Without the default setup there are no results, and every pull request waits for them.
   Wait until the first CodeQL analysis of `dev` is finished (step 2c check). Then, after the merge of PR #34 (the
   Phase 159 changes, with `branch-flow.yml` on `pull_request_target`) and before step 3, POST the Actions event
   policy that allows `pull_request_target` for `.github/workflows/branch-flow.yml` only (2f; owner decision of
   2026-12-25, applied with the owner's explicit go for the command). Then, still before step 3, verify 2f with a
   throwaway pull request into `dev`: it must show a `check-branch-flow` run from `pull_request_target` on its head
   commit; close it without a merge and delete its branch (owner decision of 2026-12-25: 2f is verified before the
   rulesets, so that step 3 never requires a check that does not report; done with PR #37).
3. POST the rulesets `dev-checks` and `dev-review`, and together with them `release-checks`, `release-review` and
   `release-branches-create` (step 3b) and the tag rulesets `release-tags` and `release-tags-create` (step 3c)
   (Task 160.110). None needs a
   check run on `main`: `release/*` branches are created from `dev`, so `ci.yml`, `branch-flow.yml` and their 16
   required jobs are on them from the start, and the tag rulesets have no status checks.
4. Open a throwaway pull request whose failing gate must block the merge, for the admin too, and a green one that the
   admin merges with `--admin` (Task 160.120, ACC-006); close the red one without a merge and delete its branch. The
   green one shows again that `check-branch-flow` runs from `pull_request_target`, now under the rulesets.
5. Create the rulesets `main-checks` and `main-review` at the first release (Task 160.130, ACC-007): after the release
   pull request `release/0.1` -> `main` is merged (SOP), `ci.yml` and `branch-flow.yml` are on `main`. Until then
   `main` holds only "Initial commit". Tracked in GitHub issue #40 (handed over to the first release when feat-25 was
   closed, owner decision of 2026-12-25).

**Warning:** a required check whose job does not exist on the target branch never reports, so it blocks every pull
request to that branch. Therefore the `main` rulesets wait until both workflows are on `main`. The same applies when a
job is renamed, removed or moved: change the checks rulesets in the same step.

## Commands

All commands use:

```bash
REPO=repos/dfch/biz.dfch.GraphMgr
```

### Step 2a: merge settings, update branch, automatic deletion

```bash
gh api -X PATCH "${REPO}" -F allow_merge_commit=true -F allow_squash_merge=false -F allow_rebase_merge=false \
  -F allow_update_branch=true -F delete_branch_on_merge=true \
  --jq '{allow_merge_commit, allow_squash_merge, allow_rebase_merge, allow_update_branch, delete_branch_on_merge}'
```

Check: `gh api "${REPO}" --jq '{allow_merge_commit, allow_squash_merge, allow_rebase_merge, allow_update_branch,
delete_branch_on_merge}'` gives `true`, `false`, `false`, `true`, `true`.

### Step 2b: Actions

The selected-actions list takes effect only when `allowed_actions` is `selected`. Set the list right after the
policy, so that no workflow runs in between with a list that is still empty.

```bash
gh api -X PUT "${REPO}/actions/permissions" --input - <<'JSON'
{ "enabled": true, "allowed_actions": "selected", "sha_pinning_required": true }
JSON

gh api -X PUT "${REPO}/actions/permissions/selected-actions" --input - <<'JSON'
{ "github_owned_allowed": true, "verified_allowed": false, "patterns_allowed": ["astral-sh/setup-uv@*"] }
JSON
```

Check:

- `gh api "${REPO}/actions/permissions"` gives `enabled` true, `allowed_actions` `selected`,
  `sha_pinning_required` true.
- `gh api "${REPO}/actions/permissions/selected-actions"` gives `github_owned_allowed` true, `verified_allowed`
  false, `patterns_allowed` `["astral-sh/setup-uv@*"]`.
- Re-run the CI of `dev` (`gh workflow run` is not possible: `ci.yml` has no `workflow_dispatch`; use
  `gh run rerun <id>` of the last `dev` run). All jobs must start; a blocked action makes the run fail at once with
  "not allowed".

### Step 2c: CodeQL default setup

```bash
gh api -X PATCH "${REPO}/code-scanning/default-setup" --input - <<'JSON'
{ "state": "configured", "languages": ["actions", "csharp", "python"], "query_suite": "default" }
JSON
```

The answer is 200 or 202 (202 with `run_id` and `run_url` of the first analysis). A 422 ("One or more languages you
selected are not present in the repository.") means that GitHub's language statistics do not list a language yet.
They lag behind the default branch: on 2026-12-24 23:18, after the merge of PR #32, `/languages` still gave only
`{"Python":133569}`, the state before the merge, and the CodeQL default setup offered `["actions","python"]`.
Recovery: wait, then read `gh api "${REPO}/languages"` and `gh api "${REPO}/code-scanning/default-setup" --jq
.languages`; when both list the language (here `C#` and `csharp`), repeat the PATCH unchanged. On 2026-12-25 00:28
GitHub had recalculated without a further merge (`{"Python":240760,"C#":12514,"Shell":6390,"Just":4750}`), and the
retry answered 202 with `run_id` 51686367153; that first analysis succeeded for `actions`, `csharp` and `python` with
0 results each.

Check:

- `gh api "${REPO}/code-scanning/default-setup" --jq '{state, languages, query_suite}'` gives `configured`,
  `["actions", "csharp", "python"]`, `default`.
- After the first run: `gh api "${REPO}/code-scanning/analyses" --jq '[.[] | {ref, tool: .tool.name, category}]'`
  lists analyses of `refs/heads/dev` with the tool `CodeQL` for the three languages.

### Step 2d: Dependabot alerts and security updates

```bash
gh api -X PUT "${REPO}/vulnerability-alerts"
gh api -X PUT "${REPO}/automated-security-fixes"
```

The security updates need the alerts, so the order is fixed.

Check:

- `gh api "${REPO}/vulnerability-alerts" --include | head -n 1` gives `HTTP/2.0 204` (404 means off).
- `gh api "${REPO}/automated-security-fixes"` gives `enabled` true.

### Step 2e: fork pull request approval

```bash
gh api -X PUT "${REPO}/actions/permissions/fork-pr-contributor-approval" -f approval_policy=all_external_contributors
```

The answer is 204 without a body.

Check: `gh api "${REPO}/actions/permissions/fork-pr-contributor-approval"` gives `approval_policy`
`all_external_contributors` (before: `first_time_contributors`).

### Step 2f: Actions event policy for `pull_request_target`

Owner decision of 2026-12-25 (G1 part 2, option (a); Task 159.150): `branch-flow.yml` keeps `pull_request_target`,
and a repository Actions event policy allows this event for `.github/workflows/branch-flow.yml` only. The owner
approved the policy in principle; the orchestrator applies it after the merge of PR #34 into `dev` and before step 3,
with the owner's explicit go for the command (a settings change under REQ-012: record the GET before and after).
The body is built from the REST schema "REST API endpoints for GitHub Actions policies"
(<https://docs.github.com/en/rest/actions/policies>). Applied on 2026-12-25 01:50 as policy id 40467 (see "The applied
state").

Before (GET on 2026-12-25): `{"total_count":0,"policies":[]}`.

```bash
gh api --method POST "${REPO}/actions/policies" --input - <<'JSON'
{
  "name": "branch-flow-pull-request-target",
  "enforcement": "active",
  "conditions": { "workflow_path": { "include": [".github/workflows/branch-flow.yml"], "exclude": [] } },
  "rules": [ { "type": "restrict_action_events", "parameters": { "allowed_events": ["pull_request_target"] } } ]
}
JSON
```

Check: `gh api "${REPO}/actions/policies" --jq '.policies[] | {id, name, enforcement}'` lists exactly one policy
`branch-flow-pull-request-target`, `enforcement` `active`; `gh api "${REPO}/actions/policies/<id>" --jq '{id, name,
enforcement, conditions, rules}'` shows `workflow_path.include` `[".github/workflows/branch-flow.yml"]` and the rule
`restrict_action_events` with `allowed_events` `["pull_request_target"]` (the list GET shows `conditions` and `rules`
as null).

Notes:

- PR #34 itself gets no `check-branch-flow` run, with or without the policy: for `pull_request_target` GitHub reads
  `branch-flow.yml` of `dev` (the default branch), which still has only the trigger `pull_request`; for
  `pull_request` it reads the file of the pull request, which has only `pull_request_target`. No ruleset requires
  the check before step 3, so this does not block PR #34.
- The docs do not say in one sentence how such a policy and the default rule combine ("The default policy does not
  replace an applicable event policy that you have already configured"). So 2f is verified with a throwaway pull
  request before step 3 ("The order", step 2): it must show a `check-branch-flow` run from `pull_request_target` on
  its head commit (`gh pr view <n> --json statusCheckRollup`, and the run's `event` in `gh run list --workflow
  branch-flow.yml`). If it does not, stop before step 3 and report to the owner. Done on 2026-12-25 with PR #37 (head
  `5d2bb87bd`): Branch flow run 51696969903, event `pull_request_target`, success; the check run `check-branch-flow`
  (app 15368) on the head SHA; the gate printed "pull request probe-branch-flow -> dev (from the REST API, current
  state)". PR #37 was closed without a merge and its branch deleted.
- The list GET `.../actions/policies` shows `conditions` and `rules` as null; the GET by id
  (`.../actions/policies/40467`) shows them.

### Step 3: the `dev` rulesets (POST)

Write the bodies to files, look at them, validate them, then send them:

```bash
D="$(mktemp -d)"
cat > "${D}/ruleset-dev-checks.json" <<'JSON'
{
  "name": "dev-checks",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] }
  },
  "bypass_actors": [],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": true,
        "required_reviewers": [],
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false,
        "allowed_merge_methods": ["merge"]
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "do_not_enforce_on_create": false,
        "required_status_checks": [
          { "context": "validate", "integration_id": 15368 },
          { "context": "commit-check", "integration_id": 15368 },
          { "context": "check-branch-flow", "integration_id": 15368 },
          { "context": "check-pins", "integration_id": 15368 },
          { "context": "check-sudo", "integration_id": 15368 },
          { "context": "check-workflows", "integration_id": 15368 },
          { "context": "workflow-scan", "integration_id": 15368 },
          { "context": "secret-scan", "integration_id": 15368 },
          { "context": "reuse-lint", "integration_id": 15368 },
          { "context": "diagrams", "integration_id": 15368 },
          { "context": "lint-python", "integration_id": 15368 },
          { "context": "format-dotnet", "integration_id": 15368 },
          { "context": "build", "integration_id": 15368 },
          { "context": "test-unit", "integration_id": 15368 },
          { "context": "test-architecture", "integration_id": 15368 },
          { "context": "test-gates", "integration_id": 15368 }
        ]
      }
    },
    {
      "type": "code_scanning",
      "parameters": {
        "code_scanning_tools": [
          { "tool": "CodeQL", "security_alerts_threshold": "high_or_higher", "alerts_threshold": "none" }
        ]
      }
    }
  ]
}
JSON

cat > "${D}/ruleset-dev-review.json" <<'JSON'
{
  "name": "dev-review",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] }
  },
  "bypass_actors": [
    { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request" }
  ],
  "rules": [
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 1,
        "dismiss_stale_reviews_on_push": true,
        "required_reviewers": [],
        "require_code_owner_review": true,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false,
        "allowed_merge_methods": ["merge"]
      }
    }
  ]
}
JSON

jq empty "${D}/ruleset-dev-checks.json" "${D}/ruleset-dev-review.json"
jq '.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks | length' \
  "${D}/ruleset-dev-checks.json"   # 16
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev-checks.json" --jq '{id, name, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev-review.json" --jq '{id, name, enforcement}'
```

Write down the `id` of each answer; they go to the plan's Updates.

### Step 3b: the `release` rulesets and `release-branches-create` (POST)

The `dev` bodies with these changes: the names `release-checks` and `release-review`, `conditions.ref_name.include`
`["refs/heads/release/**"]`, and `do_not_enforce_on_create` true in `release-checks`. Make them from the `dev` files,
so that the rules stay equal:

```bash
jq '.name = "release-checks" | .conditions.ref_name.include = ["refs/heads/release/**"]
  | (.rules[] | select(.type == "required_status_checks") | .parameters.do_not_enforce_on_create) = true' \
  "${D}/ruleset-dev-checks.json" > "${D}/ruleset-release-checks.json"
jq '.name = "release-review" | .conditions.ref_name.include = ["refs/heads/release/**"]' \
  "${D}/ruleset-dev-review.json" > "${D}/ruleset-release-review.json"
jq empty "${D}/ruleset-release-checks.json" "${D}/ruleset-release-review.json"
jq '.rules[] | select(.type == "required_status_checks") | .parameters
  | {strict_required_status_checks_policy, do_not_enforce_on_create, n: (.required_status_checks | length)}' \
  "${D}/ruleset-release-checks.json"   # true, true, 16
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-checks.json" --jq '{id, name, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-review.json" --jq '{id, name, enforcement}'

cat > "${D}/ruleset-release-branches-create.json" <<'JSON'
{
  "name": "release-branches-create",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["refs/heads/release/**"], "exclude": [] }
  },
  "bypass_actors": [
    { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always" }
  ],
  "rules": [
    { "type": "creation" }
  ]
}
JSON

jq empty "${D}/ruleset-release-branches-create.json"
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-branches-create.json" \
  --jq '{id, name, target, enforcement}'
```

The body is the one that the probe of 2026-12-25 applied as ruleset 30462518 (Phase 159).

### Step 3c: the tag rulesets `release-tags` and `release-tags-create` (POST)

```bash
cat > "${D}/ruleset-release-tags.json" <<'JSON'
{
  "name": "release-tags",
  "target": "tag",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["refs/tags/v*"], "exclude": [] }
  },
  "bypass_actors": [],
  "rules": [
    { "type": "deletion" },
    { "type": "update", "parameters": { "update_allows_fetch_and_merge": false } },
    { "type": "non_fast_forward" }
  ]
}
JSON

cat > "${D}/ruleset-release-tags-create.json" <<'JSON'
{
  "name": "release-tags-create",
  "target": "tag",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["refs/tags/v*"], "exclude": [] }
  },
  "bypass_actors": [
    { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always" }
  ],
  "rules": [
    { "type": "creation" }
  ]
}
JSON

jq empty "${D}/ruleset-release-tags.json" "${D}/ruleset-release-tags-create.json"
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-tags.json" --jq '{id, name, target, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-tags-create.json" \
  --jq '{id, name, target, enforcement}'
```

Check at the first release, after `git tag -a v0.1.0` and `git push origin v0.1.0` by the admin (SOP):
`git push --force origin <other-commit>:refs/tags/v0.1.0` and `git push origin :refs/tags/v0.1.0` must both be
rejected, also for the admin. A tag push by an account without the admin role is rejected by `release-tags-create`;
today there is no such account with write access, so this rule is checked only with the GET of "The checks after the
rulesets".

### Step 5: the `main` rulesets (POST)

The `dev` bodies with these changes: the names `main-checks` and `main-review`, `conditions.ref_name.include`
`["refs/heads/main"]`, and `strict_required_status_checks_policy` false in `main-checks` (owner decision 2 of
2026-12-24). Make them from the `dev` files, so that the other rules stay equal:

```bash
jq '.name = "main-checks" | .conditions.ref_name.include = ["refs/heads/main"]
  | (.rules[] | select(.type == "required_status_checks") | .parameters.strict_required_status_checks_policy) = false' \
  "${D}/ruleset-dev-checks.json" > "${D}/ruleset-main-checks.json"
jq '.name = "main-review" | .conditions.ref_name.include = ["refs/heads/main"]' \
  "${D}/ruleset-dev-review.json" > "${D}/ruleset-main-review.json"
jq empty "${D}/ruleset-main-checks.json" "${D}/ruleset-main-review.json"
jq '.rules[] | select(.type == "required_status_checks") | .parameters
  | {strict_required_status_checks_policy, n: (.required_status_checks | length)}' \
  "${D}/ruleset-main-checks.json"   # false, 16
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-main-checks.json" --jq '{id, name, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-main-review.json" --jq '{id, name, enforcement}'
```

### All bodies at a glance

Before each POST, list the bodies and compare them with the table of "The target state":

```bash
for F in "${D}"/ruleset-*.json; do jq empty "${F}" || echo "INVALID ${F}"; done
jq -c '{name, target, include: .conditions.ref_name.include,
  bypass: [.bypass_actors[] | "\(.actor_type):\(.actor_id):\(.bypass_mode)"], rules: [.rules[].type]}' \
  "${D}"/ruleset-*.json
```

### A later change: read, modify, PUT

PUT replaces the whole ruleset: a field that is not in the body is removed. So read the ruleset, keep the fields that
PUT accepts, change only what is needed, look at the file, then send it. Example: add a new required check to the three
checks rulesets, after its job is on every branch that the rulesets protect (see the warning in "The order"); replace
`<new-job>` with the job id:

```bash
ADD='["<new-job>"]'
for ID in <dev-checks-id> <main-checks-id> <release-checks-id>; do
  gh api "${REPO}/rulesets/${ID}" \
    | jq --argjson add "${ADD}" '{name, target, enforcement, conditions, bypass_actors,
        rules: (.rules | map(if .type == "required_status_checks"
          then .parameters.required_status_checks |= ((. + ($add | map({context: ., integration_id: 15368})))
            | unique_by(.context))
          else . end))}' > "ruleset-${ID}.json"
  jq '.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks
    | map(.context)' "ruleset-${ID}.json"
done
# After a look at the files:
# gh api --method PUT "${REPO}/rulesets/<id>" --input "ruleset-<id>.json"
```

To remove a check, use `map(select(.context != "<name>"))` instead of the addition.

## The checks after the rulesets

After step 3 (and the same for the `release`, `release-branches-create` and tag rulesets after steps 3b and 3c, and for
`main` after step 5):

```bash
gh api "${REPO}/rulesets" --jq '.[] | {id, name, target, enforcement}'
gh api "${REPO}/rulesets/<id>" --jq '{name, target, enforcement, conditions, bypass_actors,
  rules: [.rules[] | {type, parameters}]}'
gh api "${REPO}/rules/branches/dev" --jq '[.[] | {type, ruleset_id}]'
gh api "${REPO}/rules/branches/release/0.1" --jq '[.[] | {type, ruleset_id}]'
```

Expected:

- 9 rulesets after step 5 (7 after step 3c), each `enforcement` `active`, with the `target`,
  `conditions.ref_name.include`, `bypass_actors` and rule types of the table in "The target state".
- `<name>-checks`: `bypass_actors` `[]`; rules `deletion`, `non_fast_forward`, `pull_request` (0 approvals,
  `["merge"]`), `required_status_checks` with the 16 contexts, `code_scanning`; `strict` false only on `main-checks`,
  `do_not_enforce_on_create` true only on `release-checks`.
- `<name>-review`: one bypass actor, `actor_id` 5, `RepositoryRole`, `pull_request`; one rule `pull_request` with 1
  approval, `require_code_owner_review` true, `dismiss_stale_reviews_on_push` true, `["merge"]`.
- `release-tags`: `bypass_actors` `[]`; `deletion`, `update`, `non_fast_forward`. `release-tags-create`: one bypass
  actor, `actor_id` 5, `RepositoryRole`, `always`; `creation`.
- `release-branches-create`: one bypass actor, `actor_id` 5, `RepositoryRole`, `always`; `creation`.
- `rules/branches/dev` lists six rules: the five types of `dev-checks` and the `pull_request` of `dev-review` (two
  `pull_request` entries with different `ruleset_id`). `rules/branches/release/0.1` (a name that does not need to
  exist) lists seven: the five of `release-checks`, the `pull_request` of `release-review` and the `creation` of
  `release-branches-create`.

ACC-006 (Task 160.120): a throwaway branch with a failing gate (for example a file without an SPDX header and not
covered by `REUSE.toml`, which fails `reuse-lint`), a pull request into `dev` opened by the admin, then:

```bash
gh pr view <n> --json mergeStateStatus,statusCheckRollup \
  --jq '{mergeStateStatus, failed: [.statusCheckRollup[] | select(.conclusion == "FAILURE") | .name]}'
gh pr merge <n> --merge --admin   # must be rejected: the checks ruleset has no bypass
```

Expected: `mergeStateStatus` `BLOCKED`, the failing gate in `failed`, and the merge with `--admin` rejected, because
the bypass of `dev-review` does not cover the required checks of `dev-checks`. Close the pull request with
`gh pr close <n> --delete-branch`.

The positive case (Task 160.120, Phase 159): a second throwaway pull request of the admin into `dev` with every check
green (for example a one-line change of a comment):

```bash
gh pr merge <n> --merge            # must be rejected: review required (the admin is the author)
gh pr merge <n> --merge --admin    # must succeed: the bypass of dev-review, with every check of dev-checks green
```

Expected, as in the probe (G4a, G4b): the merge without `--admin` is rejected ("the base branch policy prohibits the
merge"), and the merge with `--admin` creates a merge commit. In the same pull request, confirm that the check run
`check-branch-flow` of the `pull_request_target` workflow is attached to the head commit
(`gh pr view <n> --json statusCheckRollup`). Revert the change with a normal pull request if it is not wanted on
`dev`.

## The limits of the controls

Stated plainly (review finding I3 of Phase 159):

1. **The gates of `ci.yml` run the code of the pull request.** For a `pull_request` event the workflow file and the
   gate scripts come from the pull request (its merge commit), so a pull request can change or weaken a gate and be
   checked by its own version. For every contributor except the admin, the code owner review of the `<name>-review`
   rulesets covers this: every path has a code owner (catch-all `* @dfch`), and `.github/`, `scripts/`, the
   `justfile` and `tools/` are listed explicitly. `check-branch-flow` is not affected since Phase 159: with
   `pull_request_target` its workflow and gate come from the default branch.
2. **A required check is matched only by its name and the app.** A context with `integration_id` 15368 is satisfied by
   any GitHub Actions job with that name, also by a job that a pull request adds to a workflow of its own. Again the
   code owner review covers this for every contributor except the admin.
3. **The admin can weaken a gate in their own pull request** and merge it through the bypass of the review ruleset.
   So "nobody can skip the checks" means: nobody can merge with a red or missing required check, but the checks are
   the checks as the pull request defines them. The admin's own changes to `.github/`, `scripts/`, the `justfile` and
   `tools/` are reviewed by nobody but the admin.

## Evidence: the probe repository (2026-12-25, owner decision G3 (a), Phase 159)

The owner had the open points on the creation of a release branch and on the bypass scope checked on a throwaway
public repository, `dfch/graphmgr-ruleset-probe`, with the bodies of this document: `release-checks` (ruleset id
30462514), `release-review` (30462515), `release-branches-create` (30462518), and for the tests on `main`
`main-checks-lite` (30462573: `deletion`, `non_fast_forward`, `pull_request` with 0 approvals and merge only, no
bypass) and `main-review` (30462575: the `dev-review` body). CODEOWNERS on the probe's `main` is `* @dfch`.

| Test | Action (admin) | Result |
|---|---|---|
| T1 | `git push origin HEAD:refs/heads/release/test` (tip = `main`) | accepted; "Bypassed rule violations ... Cannot create ref due to creations being restricted" |
| T2 | `POST git/refs` `refs/heads/release/test2` | accepted |
| T3 | push of a new commit to the existing `release/test` | rejected, GH013: "Changes must be made through a pull request", "15 of 15 required status checks are expected", "Waiting for Code Scanning results" |
| T4 | delete `release/test2` | rejected, GH013: "Cannot delete this branch" |
| T5 | push that creates `release/test3` with a new commit that is on no other branch | accepted, only the `creation` rule bypassed |
| G4a | PR #1 `feat-probe` -> `main`, `gh pr merge --merge` | rejected: "the base branch policy prohibits the merge" (`REVIEW_REQUIRED`) |
| G4b | the same PR, `gh pr merge --merge --admin` | merged (`493d597`) |
| G4c | `main-checks-lite` with a required check `never-runs` (15368, no bypass); PR #2, `gh pr merge --merge --admin` | rejected: "Required status check "never-runs" is expected."; the PR stays open |

Consequences: the `pull_request` rule of a checks ruleset does not block the creation of a branch (so
`do_not_enforce_on_create` and `release-branches-create` decide the creation), updates need a pull request with the
checks also for the admin, the deletion is blocked; the admin's bypass of a review ruleset does not skip the required
checks of a checks ruleset without bypass (the per-ruleset scope, confirmed). T5 led to the change of `commit-check`
for push events (Phase 159). Limitation: only the admin account exists, so the case of a non-admin who is blocked from
creating `release/*` was not exercised. The owner deleted the probe repository; the agents did not touch it (GET on
2026-12-25: 404).

## Points for the owner

- **The first release to `main` (resolved by owner decision 3 of 2026-12-24).** `main` is only "Initial commit"
  (`2e39694`), an ancestor of `dev`. The old commit "Import GraphMgr design and specs from RelMgr" (`e7c7d12`) is on
  `dev` and not on `main`, and it does not follow Conventional Commits. Before Phase 157, a release pull request into
  `main` and the push run of its merge failed `commit-check` on this commit (`commit-check` on
  `origin/main..origin/dev`: checked 92, failed 1). Since Phase 157, `commit-check` checks only the commits that are
  not yet on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`): everything on those branches was
  checked when its pull request was merged. The same range now gives checked 0, failed 0. So the first release is a
  normal release pull request `release/0.1` -> `main` (SOP). Since Phase 159 a push run skips only the commits on the
  other protected branches (not on the pushed one): the push of the release merge to `main` skips the commits on
  `origin/dev` and `origin/release/0.1`, so it also passes, and a commit that came onto a protected branch without a
  pull request (probe T5) is checked. The two commits that predate the rule stay (decision 4: no history rewrite).
- **`strict` and merge commits (resolved by decision 2 of 2026-12-24; the back-merge by finding E1 of Phase 159).** A
  release merge commit on `main` is on no release branch and not on `dev`. With `strict` on `main`, the next release
  pull request would be "not up to date" until `main` is merged into the release branch. Therefore `strict` is false on
  `main`; `dev` and `release/*` keep it. `main` is never merged back into `dev`: its merge commit adds no content that
  `release/x.y` does not have, and `release/x.y` is merged back into `dev` (SOP).
  Because `strict` is on for `dev`, a pull request `release/x.y` -> `dev` is out of date as soon as `dev` moves on, and
  its "Update branch" would merge `dev` into `release/x.y`: that is forbidden by the branch model and is also rejected,
  because `release-checks` requires a pull request for every push to a release branch (review finding E1 of Phase
  159). So the back-merge (SOP step 8) is always a pull request from a short-lived branch that was created from `dev`
  and merges `origin/release/x.y` with a merge commit; "Update branch" on that pull request is harmless (it merges
  `dev` into the short-lived branch). The same holds for hotfixes and stabilization fixes: they reach `release/x.y`
  by a pull request from a short-lived branch created from `release/x.y`.
- **A pull request whose base is changed to `main` (resolved by decision 1 of Phase 158).** `check-branch-flow` runs
  in `branch-flow.yml`, which also runs on the activity type `edited`; since Phase 159 the gate checks the current
  base from the REST API, not the stored payload.
- **A pull request from a fork into `main` (resolved by decision 2 of Phase 158).** `check-branch-flow` fails it, also
  when the fork branch is named `release/*`.
- **`allow_update_branch` and `delete_branch_on_merge` (resolved by decisions 9 and 10 of Phase 158).** Both true.
- **Creating `release/x.y` by a push (resolved by the probe of 2026-12-25, owner decision G3 (a), and the ruleset
  `release-branches-create`, owner decision G2).** The `pull_request` rule of `release-checks` does not block the
  creation of a branch, and the required checks are not enforced on the creation; every later push needs a pull
  request with the checks, also for the admin, and the deletion is blocked (probe T1 to T4). Only the admin can create
  a release branch (`release-branches-create`). See "Evidence: the probe repository".
- **The Actions event policy for `pull_request_target` (resolved by the owner decision of 2026-12-25, option (a);
  Task 159.150).** `branch-flow.yml` uses `pull_request_target` (owner decision G1, part 2), but GitHub blocks this
  event by default in public repositories since 2026-12-02. The owner keeps `pull_request_target` and approved in
  principle a repository Actions policy that allows the event for `.github/workflows/branch-flow.yml` only. The
  command, its check and the notes are step 2f; the orchestrator applies it after the merge of PR #34 and before
  step 3, with the owner's explicit go for the command. Applied on 2026-12-25 01:50 (policy id 40467) and verified
  before step 3 with the throwaway PR #37.
- **Code owner coverage (resolved by the owner decision of 2026-12-24, Task 158.140).** `require_code_owner_review`
  applies only to the files that `.github/CODEOWNERS` covers. Before the decision CODEOWNERS listed only the
  gate-defining paths (`.github/`, `justfile`, `scripts/`, `tools/`, `.pre-commit-config.yaml`, `global.json`,
  `Directory.*.props`, `docs/dec/`, `AGENTS.md`), so a pull request that changed only other files (for example `src/`)
  needed 1 approval by anybody with write access, not by a code owner. Following the principle "do not assume that
  only `dfch` opens pull requests", CODEOWNERS now has the catch-all `* @dfch` as its first rule (REQ-008); the
  explicit entries stay after it (the last matching pattern wins) and mark the gate-defining paths. So every pull
  request of a contributor other than the admin needs the code owner's review for every path.
