# Branch Protection and Repository Settings

This document holds the procedure and the target state for the GitHub settings of feat-25-ci-foundation (REQ-010 to
REQ-012, REQ-014, ACC-006 to ACC-008, ACC-010). It is plain Markdown, not a specmgr document. `REUSE.toml` covers it
(`.specmgr/**`). The branch model and the release procedure that these settings protect are in the SOP "Release: Branch
Model and Release Procedure" (owner decisions of 2026-12-24, Phase 157). Phase 158 hardened the target for more than one
contributor (owner decisions of 2026-12-24, Phase 158): every control holds regardless of who opens a pull request.

## Who does what

- The owner (`dfch`, today the only collaborator, role admin) approves each change before it is made. Nothing in this
  document is applied without that approval.
- After the approval, the agent or the owner runs the commands. Each command needs admin rights on
  `dfch/biz.dfch.GraphMgr`.
- For each change, the GET output before and after the change goes to the plan's Updates (REQ-012).
- The agents that wrote this document ran GET calls only.

The tasks: 160.110 (settings, and the `dev`, `release/*` and tag rulesets), 160.120 (the throwaway pull request),
160.130 (the `main` rulesets, at the first release).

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

Eight rulesets. Each protected branch target (`dev`, `main`, `release/*`) has two rulesets (owner decision 4 of
Phase 158, which supersedes Q5):

- **`<name>-checks`**, with **no bypass actors**: the rules that nobody may skip, the admin included.
- **`<name>-review`**, with the admin role as the only bypass actor, in mode `pull_request`: the required review.

The two tag rulesets: `release-tags` makes the release tags immutable for everyone, and `release-tags-create` allows
only the admin to create them (owner decision 5 of Phase 158).

| Ruleset | `target` | `conditions.ref_name.include` | `bypass_actors` | Rules |
|---|---|---|---|---|
| `dev-checks` | `branch` | `["~DEFAULT_BRANCH"]` | none | `deletion`, `non_fast_forward`, `pull_request` (0 approvals), `required_status_checks` (strict true), `code_scanning` |
| `dev-review` | `branch` | `["~DEFAULT_BRANCH"]` | `RepositoryRole` 5 (admin), `pull_request` | `pull_request` (1 approval, code owner review) |
| `main-checks` | `branch` | `["refs/heads/main"]` | none | as `dev-checks`, but strict **false** |
| `main-review` | `branch` | `["refs/heads/main"]` | `RepositoryRole` 5 (admin), `pull_request` | as `dev-review` |
| `release-checks` | `branch` | `["refs/heads/release/**"]` | none | as `dev-checks`, with `do_not_enforce_on_create` **true** |
| `release-review` | `branch` | `["refs/heads/release/**"]` | `RepositoryRole` 5 (admin), `pull_request` | as `dev-review` |
| `release-tags` | `tag` | `["refs/tags/v*"]` | none | `deletion`, `update`, `non_fast_forward` |
| `release-tags-create` | `tag` | `["refs/tags/v*"]` | `RepositoryRole` 5 (admin), **`always`** | `creation` |

Every ruleset has `enforcement` `active`.

The rules of the `<name>-checks` rulesets (owner decisions Q1, Q6; decision 2 of 2026-12-24 for `strict`; decision 4
of Phase 158):

- `deletion` and `non_fast_forward`: a branch cannot be deleted or force-pushed, by anybody.
- `pull_request`: `required_approving_review_count` 0, `require_code_owner_review` false,
  `dismiss_stale_reviews_on_push` true, `require_last_push_approval` false, `required_review_thread_resolution` false,
  `allowed_merge_methods` `["merge"]` (Q1). Every change goes through a pull request; nobody can push directly.
- `required_status_checks`: the 15 checks below, each with `integration_id` 15368 (GitHub Actions).
  `strict_required_status_checks_policy` (the branch must be up to date with its base before the merge) is true on
  `dev` and `release/*` and **false on `main`** (owner decision 2 of 2026-12-24): the head of a release pull request,
  `release/x.y`, has passed all checks already, and with `strict` on `main` every release after the first would need
  a pointless merge of `main` into `release/x.y` first, because the release merge commit on `main` is on no release
  branch. `do_not_enforce_on_create` is false on `dev` and `main`, and true on `release/*`: a release branch is created
  by a push of the `dev` tip (SOP step 2), whose checks ran on `dev`; the checks must not stop the creation of the
  branch. Every later change of `release/x.y` comes through a pull request with all checks.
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
  the important CodeQL checks to run". The current docs do not state the per-ruleset scope in one sentence; it follows
  from the aggregation above (the rules of the checks ruleset apply to everybody, because it has no bypass list).
- **Consequences:** nobody, the admin included, can skip the required checks, the `code_scanning` rule, the merge-only
  rule, the deletion block or the force-push block, and nobody can push directly to a protected branch. The admin can
  merge their own pull request without a second person: GitHub does not let the author approve their own pull request,
  and the admin bypasses the review ruleset in the merge box ("For pull requests only": "The selected actor is now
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

### The 15 required checks

The check name is the job id, because the jobs have no `name:`. The 15 required checks are all 14 jobs of
`.github/workflows/ci.yml`, plus the job `check-branch-flow` of `.github/workflows/branch-flow.yml` (Phase 158). The gate
`diagrams` is not a job of `ci.yml` until PR #30 (GitHub issue #22) is merged (owner decision of 2026-12-24, Option A,
Task 158.150); it runs only locally with `just diagrams`. A required status check
of a ruleset is matched by its name and its `integration_id`; the workflow that runs it does not matter, so the move of
`check-branch-flow` into its own workflow changes neither the name nor the list.

From `ci.yml`: `validate`, `commit-check`, `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`,
`secret-scan`, `reuse-lint`, `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`, `test-gates`.
From `branch-flow.yml`: `check-branch-flow`.

`check-branch-flow` (Phase 157, hardened in Phase 158) enforces the rules that the rulesets cannot express: a pull
request into `main` must come from a `release/*` branch, and from this repository, not from a fork
(`pull_request.head.repo.full_name` equal to `pull_request.base.repo.full_name`). On `dev` and `release/*` it passes
every pull request, so it is required in all three checks rulesets (the same list everywhere). `branch-flow.yml` runs on
the `pull_request` activity types `opened`, `reopened`, `synchronize` and `edited`; GitHub sends `edited` when "the
title or body of a pull request was edited, or the base branch of a pull request was changed" (webhook reference,
`pull_request`, <https://docs.github.com/en/webhooks/webhook-events-and-payloads#pull_request>). So a pull request
whose base is changed to `main` is checked again against the new base, and only this cheap job runs again on an edit.

For a `pull_request` event the workflow file and the gate scripts come from the pull request itself, so a pull request
could change a gate. Every path, `.github/` and `scripts/` included, has a code owner (`.github/CODEOWNERS`, with the
catch-all `* @dfch` and explicit entries for the gate-defining paths), so the review rulesets require
the code owner's approval for such a change by anybody but the admin, and the fork pull request approval (step 2e) stops
the workflows of a fork from running before a maintainer has looked at them.

The follow-up after PR #30 renders the SVGs with `just render-diagrams`, adds the job `diagrams` to `ci.yml` again,
and then adds `diagrams` as the 16th required check with the read-modify-PUT pattern below to the three checks
rulesets. Add the check only after the job is on the target branch (see the warning in "The order").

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
  <https://docs.github.com/en/rest/actions/permissions?apiVersion=2022-11-28>). No workflow uses
  `pull_request_target`, which this setting does not cover.
- `allow_update_branch` (decision 9): `strict` is on for `dev` and `release/*`, so the "Update branch" button of a pull
  request merges the base into the head without a local checkout.
- `delete_branch_on_merge` (decision 10): the head branch of a merged pull request is deleted, so feature branches go
  away after the merge. `release/x.y` stays: it is the head of the release pull request into `main` and of the
  back-merge into `dev`, and the `deletion` rule of `release-checks` blocks its deletion. GitHub docs "Managing the
  automatic deletion of branches"
  (<https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-the-automatic-deletion-of-branches>):
  "Branch protection rules and repository rules can also prevent branches being automatically deleted." For a pull
  request from a fork, GitHub uses the setting of the fork, not of this repository (same page).

## The order

1. The pull request of this feature is merged into `dev`, with every job green. Its runs create the
   15 check names (14 from `ci.yml`, `check-branch-flow` from `branch-flow.yml`). GitHub lists a check in the ruleset
   UI only after it ran in the last 7 days; the API accepts the name earlier, but a check that never reports blocks the
   merge.
2. Change the repository settings: merge settings with `allow_update_branch` and `delete_branch_on_merge` (2a),
   Actions (2b), CodeQL (2c), Dependabot alerts and security updates (2d), fork pull request approval (2e). Turn on
   CodeQL **before** the `code_scanning` rule: the rule needs CodeQL results for the commit and for the branch that
   the pull request updates. Without the default setup there are no results, and every pull request waits for them.
   Wait until the first CodeQL analysis of `dev` is finished (step 2c check).
3. POST the rulesets `dev-checks` and `dev-review`, and together with them `release-checks` and `release-review`
   (step 3b) and the tag rulesets `release-tags` and `release-tags-create` (step 3c) (Task 160.110). None needs a
   check run on `main`: `release/*` branches are created from `dev`, so `ci.yml`, `branch-flow.yml` and their 15
   required jobs are on them from the start, and the tag rulesets have no status checks.
4. Open a throwaway pull request whose failing gate must block the merge, for the admin too (Task 160.120, ACC-006),
   then close it without a merge and delete its branch.
5. Create the rulesets `main-checks` and `main-review` at the first release (Task 160.130, ACC-007): after the release
   pull request `release/0.1` -> `main` is merged (SOP), `ci.yml` and `branch-flow.yml` are on `main`. Until then
   `main` holds only "Initial commit".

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

The answer is 200 or 202 (202 with `run_id` and `run_url` of the first analysis). A 422 means a language is not
found on the default branch; that happens only before step 1.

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
  "${D}/ruleset-dev-checks.json"   # 15
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev-checks.json" --jq '{id, name, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev-review.json" --jq '{id, name, enforcement}'
```

Write down the `id` of each answer; they go to the plan's Updates.

### Step 3b: the `release` rulesets (POST)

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
  "${D}/ruleset-release-checks.json"   # true, true, 15
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-checks.json" --jq '{id, name, enforcement}'
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-review.json" --jq '{id, name, enforcement}'
```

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
  "${D}/ruleset-main-checks.json"   # false, 15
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
PUT accepts, change only what is needed, look at the file, then send it. Example: add `diagrams` as the 16th required
check to the three checks rulesets (the follow-up after PR #30, when the job `diagrams` is in `ci.yml` again):

```bash
ADD='["diagrams"]'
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

After step 3 (and the same for the `release` and tag rulesets after steps 3b and 3c, and for `main` after step 5):

```bash
gh api "${REPO}/rulesets" --jq '.[] | {id, name, target, enforcement}'
gh api "${REPO}/rulesets/<id>" --jq '{name, target, enforcement, conditions, bypass_actors,
  rules: [.rules[] | {type, parameters}]}'
gh api "${REPO}/rules/branches/dev" --jq '[.[] | {type, ruleset_id}]'
```

Expected:

- 8 rulesets after step 5 (6 after step 3c), each `enforcement` `active`, with the `target`,
  `conditions.ref_name.include`, `bypass_actors` and rule types of the table in "The target state".
- `<name>-checks`: `bypass_actors` `[]`; rules `deletion`, `non_fast_forward`, `pull_request` (0 approvals,
  `["merge"]`), `required_status_checks` with the 15 contexts, `code_scanning`; `strict` false only on `main-checks`,
  `do_not_enforce_on_create` true only on `release-checks`.
- `<name>-review`: one bypass actor, `actor_id` 5, `RepositoryRole`, `pull_request`; one rule `pull_request` with 1
  approval, `require_code_owner_review` true, `dismiss_stale_reviews_on_push` true, `["merge"]`.
- `release-tags`: `bypass_actors` `[]`; `deletion`, `update`, `non_fast_forward`. `release-tags-create`: one bypass
  actor, `actor_id` 5, `RepositoryRole`, `always`; `creation`.
- `rules/branches/dev` lists six rules: the five types of `dev-checks` and the `pull_request` of `dev-review` (two
  `pull_request` entries with different `ruleset_id`).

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

## Points for the owner

- **The first release to `main` (resolved by owner decision 3 of 2026-12-24).** `main` is only "Initial commit"
  (`2e39694`), an ancestor of `dev`. The old commit "Import GraphMgr design and specs from RelMgr" (`e7c7d12`) is on
  `dev` and not on `main`, and it does not follow Conventional Commits. Before Phase 157, a release pull request into
  `main` and the push run of its merge failed `commit-check` on this commit (`commit-check` on
  `origin/main..origin/dev`: checked 92, failed 1). Since Phase 157, `commit-check` checks only the commits that are
  not yet on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`): everything on those branches was
  checked when its pull request was merged. The same range now gives checked 0, failed 0. So the first release is a
  normal release pull request `release/0.1` -> `main` (SOP); push runs on protected branches have nothing new to
  check. The two commits that predate the rule stay (decision 4: no history rewrite).
- **`strict` and merge commits (resolved by decision 2 of 2026-12-24).** A release merge commit on `main` is on no
  release branch and not on `dev`. With `strict` on `main`, the next release pull request would be "not up to date"
  until `main` is merged into the release branch. Therefore `strict` is false on `main`; `dev` and `release/*` keep
  it. `main` is never merged back into `dev`: its merge commit adds no content that `release/x.y` does not have, and
  `release/x.y` is merged back into `dev` (SOP).
- **A pull request whose base is changed to `main` (resolved by decision 1 of Phase 158).** `check-branch-flow` runs
  in `branch-flow.yml`, which also runs on the activity type `edited`; the gate checks the current base of the payload.
- **A pull request from a fork into `main` (resolved by decision 2 of Phase 158).** `check-branch-flow` fails it, also
  when the fork branch is named `release/*`.
- **`allow_update_branch` and `delete_branch_on_merge` (resolved by decisions 9 and 10 of Phase 158).** Both true.
- **To verify at the first release: creating `release/x.y` by a push.** SOP step 2 creates `release/x.y` with
  `git push`. `do_not_enforce_on_create` covers only the required status checks; the docs read for this phase do not
  say whether the `pull_request` rule of `release-checks` (no bypass) also rejects the push that creates a new
  matching branch. This is not new in Phase 158 (the `release` ruleset of Phase 157 had the same rule), but the admin
  can no longer bypass it. If the push is rejected, the owner decides how release branches are created.
- **Code owner coverage (resolved by the owner decision of 2026-12-24, Task 158.140).** `require_code_owner_review`
  applies only to the files that `.github/CODEOWNERS` covers. Before the decision CODEOWNERS listed only the
  gate-defining paths (`.github/`, `justfile`, `scripts/`, `tools/`, `.pre-commit-config.yaml`, `global.json`,
  `Directory.*.props`, `docs/dec/`, `AGENTS.md`), so a pull request that changed only other files (for example `src/`)
  needed 1 approval by anybody with write access, not by a code owner. Following the principle "do not assume that
  only `dfch` opens pull requests", CODEOWNERS now has the catch-all `* @dfch` as its first rule (REQ-008); the
  explicit entries stay after it (the last matching pattern wins) and mark the gate-defining paths. So every pull
  request of a contributor other than the admin needs the code owner's review for every path.
