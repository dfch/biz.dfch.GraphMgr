# Branch Protection and Repository Settings

This document holds the procedure and the target state for the GitHub settings of feat-25-ci-foundation (REQ-010 to
REQ-012, ACC-006 to ACC-008). It is plain Markdown, not a specmgr document. `REUSE.toml` covers it (`.specmgr/**`).

## Who does what

- The owner (`dfch`, the only collaborator, role admin) approves each change before it is made. Nothing in this
  document is applied without that approval.
- After the approval, the agent or the owner runs the commands. Each command needs admin rights on
  `dfch/biz.dfch.GraphMgr`.
- For each change, the GET output before and after the change goes to the plan's Updates (REQ-012).
- The agent that wrote this document ran GET calls only.

The tasks: 160.110 (settings and the `dev` ruleset), 160.120 (the throwaway pull request), 160.130 (the `main`
ruleset).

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
| `.../code-scanning/default-setup` | `state` `not-configured`, `languages` `["python"]` (detected), `query_suite` `default`, `threat_model` `remote` |
| `.../code-scanning/analyses` | 404 "no analysis found" |
| `.../vulnerability-alerts` | 404 (Dependabot alerts off) |
| `.../automated-security-fixes` | `enabled` false |
| `.../collaborators` | `dfch`, `admin` (the only one) |
| `.../actions/runs` | `total_count` 0 (no workflow has run yet) |
| branches | `dev` at `a6d1d73`, `main` at `2e39694` ("Initial commit", an ancestor of `dev`; 108 commits behind) |

## The target state

### Rulesets

Two rulesets with the same rules. Only the name and the condition differ.

| Field | `dev` | `main` |
|---|---|---|
| `target` | `branch` | `branch` |
| `enforcement` | `active` | `active` |
| `conditions.ref_name.include` | `["~DEFAULT_BRANCH"]` | `["refs/heads/main"]` |
| `bypass_actors` | `RepositoryRole` `actor_id` 5 (admin), `bypass_mode` `pull_request` | same |

The rules (owner decisions Q1, Q5, Q6):

- `deletion` and `non_fast_forward`: a branch cannot be deleted or force-pushed.
- `pull_request`: `required_approving_review_count` 0, `require_code_owner_review` false,
  `dismiss_stale_reviews_on_push` true, `require_last_push_approval` false, `required_review_thread_resolution` false,
  `allowed_merge_methods` `["merge"]` (Q1).
- `required_status_checks`: `strict_required_status_checks_policy` true, `do_not_enforce_on_create` false, the 14
  checks below, each with `integration_id` 15368 (GitHub Actions).
- `code_scanning`: tool `CodeQL`, `security_alerts_threshold` `high_or_higher`, `alerts_threshold` `none`. A pull
  request is blocked by a new CodeQL alert with security severity High or Critical. It is not a status check; GitHub
  evaluates it in the merge box.

Bypass: `actor_id` 5 of the type `RepositoryRole` is the admin role (2 is maintain, 4 is write). The REST docs do not
list the ids; the value is confirmed by the ruleset 30049580 of `dfch/biz.dfch.SpecMgr` (GET, `actor_id` 5,
`RepositoryRole`), and by the Terraform GitHub provider documentation. Mode `pull_request` (not `always`): the admin
can merge a pull request with a missing or failed check, but cannot push directly to the branch. With 0 required
approvals, the bypass is needed only when a check fails or does not run.

### The 14 required checks

The check name is the job id of `.github/workflows/ci.yml`, because the jobs have no `name:`. Every job is a required
check except `diagrams`, which stays a report until GitHub issue #22 has rendered `diagrams/uc/*.puml`.

`validate`, `commit-check`, `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`, `secret-scan`,
`reuse-lint`, `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`, `test-gates`.

When `diagrams` becomes a gate (after issue #22), add it with the read-modify-PUT pattern below.

### Repository settings (Q6, REQ-011)

| Setting | Before | Target |
|---|---|---|
| `allow_merge_commit` / `allow_squash_merge` / `allow_rebase_merge` | true / true / true | true / false / false |
| Actions `allowed_actions` | `all` | `selected` |
| Actions `sha_pinning_required` | false | true |
| Selected actions: `github_owned_allowed` | (n/a) | true |
| Selected actions: `verified_allowed` | (n/a) | false |
| Selected actions: `patterns_allowed` | (n/a) | `["astral-sh/setup-uv@*"]` |
| CodeQL default setup | `not-configured` | `configured`, languages `actions`, `csharp`, `python`, `query_suite` `default` |
| Dependabot alerts | off | on |
| Dependabot security updates | off | owner's choice (see below) |

Notes:

- The actions in `.github/`: `actions/checkout`, `actions/setup-dotnet` (GitHub-owned) and `astral-sh/setup-uv` (the
  only other one), plus the local `./.github/actions/setup`. Local actions are always allowed. `github_owned_allowed`
  covers the `actions` and `github` organizations, so it also covers `github/codeql-action` of the CodeQL default
  setup.
- `verified_allowed` false: "verified creator" allows every action of a Marketplace verified creator, and no workflow
  needs one. Each new third-party action becomes one more entry in `patterns_allowed`, which a code owner reviews.
- `@*` in the pattern: Dependabot updates the SHA pin, so a pattern with a fixed SHA or tag would block its pull
  requests. `sha_pinning_required` still forces a full SHA in `uses:`.
- Dependabot update jobs run as GitHub-managed dynamic workflows and are not blocked by the allowed-actions policy
  (GitHub docs, "Dependabot on GitHub Actions runners").
- CodeQL language identifiers of the REST API: `actions`, `c-cpp`, `csharp`, `go`, `java-kotlin`,
  `javascript-typescript`, `python`, `ruby`, `swift`. `query_suite` is `default` or `extended`; `default` is the
  current value, and the `code_scanning` rule blocks only High and Critical alerts, so `default` is enough.
- Dependabot security updates (`PUT .../automated-security-fixes`): an option for the owner. Q6 asks only for the
  alerts. On: Dependabot opens a pull request for a vulnerable dependency at once (the `cooldown` of
  `dependabot.yml` applies only to version updates). Off: the alert is shown, and the weekly version update or a manual
  change fixes it. They need the alerts on.

## The order

1. The pull request of this feature is merged into `dev`, with every job green except `diagrams`. Its run creates the
   14 check names. GitHub lists a check in the ruleset UI only after it ran in the last 7 days; the API accepts the
   name earlier, but a check that never reports blocks the merge.
2. Change the repository settings: merge methods, Actions, CodeQL, Dependabot. Turn on CodeQL **before** the
   `code_scanning` rule: the rule needs CodeQL results for the commit and for the branch that the pull request
   updates. Without the default setup there are no results, and every pull request waits for them. Wait until the
   first CodeQL analysis of `dev` is finished (step 2 check).
3. POST the `dev` ruleset (Task 160.110).
4. Open a throwaway pull request whose failing gate must block the merge (Task 160.120, ACC-006), then close it
   without a merge and delete its branch.
5. Create the `main` ruleset only after the workflow is on `main` (Task 160.130, ACC-007).

**Warning:** a required check whose job does not exist on the target branch never reports, so it blocks every pull
request to that branch. Therefore the `main` ruleset waits until `ci.yml` is on `main`. The same applies when a job is
renamed or removed: change the ruleset in the same step.

## Commands

All commands use:

```bash
REPO=repos/dfch/biz.dfch.GraphMgr
```

### Step 2a: merge settings

```bash
gh api -X PATCH "${REPO}" -F allow_merge_commit=true -F allow_squash_merge=false -F allow_rebase_merge=false \
  --jq '{allow_merge_commit, allow_squash_merge, allow_rebase_merge}'
```

Check: `gh api "${REPO}" --jq '{allow_merge_commit, allow_squash_merge, allow_rebase_merge}'` gives `true`, `false`,
`false`.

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

### Step 2d: Dependabot

```bash
gh api -X PUT "${REPO}/vulnerability-alerts"
# Only if the owner chooses the security updates as well:
# gh api -X PUT "${REPO}/automated-security-fixes"
```

Check:

- `gh api "${REPO}/vulnerability-alerts" --include | head -n 1` gives `HTTP/2.0 204` (404 means off).
- `gh api "${REPO}/automated-security-fixes"` gives `enabled` false (or true if chosen).

### Step 3: the `dev` ruleset (POST)

Write the body to a file, look at it, validate it, then send it:

```bash
D="$(mktemp -d)"
cat > "${D}/ruleset-dev.json" <<'JSON'
{
  "name": "dev",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] }
  },
  "bypass_actors": [
    { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request" }
  ],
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

jq empty "${D}/ruleset-dev.json" && jq '.rules[] | select(.type == "required_status_checks")
  | .parameters.required_status_checks | length' "${D}/ruleset-dev.json"   # 14
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev.json" --jq '{id, name, enforcement}'
```

Write down the `id` of the answer; it goes to the plan's Updates.

### Step 5: the `main` ruleset (POST)

The same body with two changes: `name` `main` and `conditions.ref_name.include` `["refs/heads/main"]`. Make it
from the `dev` file, so that the rules stay equal:

```bash
jq '.name = "main" | .conditions.ref_name.include = ["refs/heads/main"]' "${D}/ruleset-dev.json" \
  > "${D}/ruleset-main.json"
jq empty "${D}/ruleset-main.json"
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-main.json" --jq '{id, name, enforcement}'
```

### A later change: read, modify, PUT

PUT replaces the whole ruleset: a field that is not in the body is removed. So read the ruleset, keep the fields that
PUT accepts, change only what is needed, look at the file, then send it. Example: add `diagrams` as a required check
(after issue #22) to both rulesets:

```bash
ADD='["diagrams"]'
for ID in <dev-id> <main-id>; do
  gh api "${REPO}/rulesets/${ID}" \
    | jq --argjson add "${ADD}" '{name, target, enforcement, conditions, bypass_actors,
        rules: (.rules | map(if .type == "required_status_checks"
          then .parameters.required_status_checks |= ((. + ($add | map({context: ., integration_id: 15368})))
            | unique_by(.context))
          else . end))}' > "ruleset-${ID}.json"
  jq '.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks
    | map(.context)' "ruleset-${ID}.json"
done
# After a look at both files:
# gh api --method PUT "${REPO}/rulesets/<id>" --input "ruleset-<id>.json"
```

To remove a check, use `map(select(.context != "<name>"))` instead of the addition.

## The checks after the rulesets

After step 3 (and the same for `main` after step 5):

```bash
gh api "${REPO}/rulesets" --jq '.[] | {id, name, enforcement}'
gh api "${REPO}/rulesets/<id>" --jq '{name, target, enforcement, conditions, bypass_actors,
  rules: [.rules[] | {type, parameters}]}'
gh api "${REPO}/rules/branches/dev" --jq '[.[].type]'
```

Expected:

- `enforcement` `active`; `conditions.ref_name.include` `["~DEFAULT_BRANCH"]` (`main`: `["refs/heads/main"]`).
- `bypass_actors`: one entry, `actor_id` 5, `RepositoryRole`, `pull_request`.
- `rules` types: `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`, `code_scanning`; the
  parameters as in the body above, with the 14 contexts.
- `rules/branches/dev` lists the same five types.

ACC-006 (Task 160.120): a throwaway branch with a failing gate (for example a file without an SPDX header and not
covered by `REUSE.toml`, which fails `reuse-lint`), a pull request into `dev`, then:

```bash
gh pr view <n> --json mergeStateStatus,statusCheckRollup \
  --jq '{mergeStateStatus, failed: [.statusCheckRollup[] | select(.conclusion == "FAILURE") | .name]}'
```

Expected: `mergeStateStatus` `BLOCKED` and the failing gate in `failed`. The merge button is blocked for a normal
merge; only the admin bypass is offered. Close the pull request with `gh pr close <n> --delete-branch`.

## Points for the owner

- **The first release to `main` (open owner decision for Task 160.130).** `main` is only "Initial commit"
  (`2e39694`), an ancestor of `dev`. The old commit "Import GraphMgr design and specs from RelMgr" (`e7c7d12`) is on
  `dev` and not on `main`, and it does not follow Conventional Commits. Both ways to bring `dev` to `main` leave
  **one red `commit-check` run on `main`**:
  - (a) Fast-forward `main` to `dev` before the `main` ruleset exists
    (`git push origin origin/dev:refs/heads/main`). With the fast-forward, `ci.yml` is on `main`, and
    `on: push: branches: [dev, main]` starts a push run. `commit_check.py` takes the push range `before..after`
    from the event, that is `2e39694..<dev tip>`: on 2026-12-23 it held 92 non-merge commits, and the old commit
    fails (`just commit-check 2e39694..origin/dev`: checked 92, failed 1).
  - (b) A release pull request `dev` to `main`, merged once with the admin bypass. Its pull request run fails for
    the same commit, and so does the push run of the merge: `git rev-list --no-merges` skips the merge commit, but
    still lists the old commit in `before..after`.

  The mitigation options for the owner:
  1. Accept the one red `commit-check` run on `main` and record it (with its run id) in the plan's Updates. Later
     push ranges on `main` start at a commit that is already on `main`, so the next runs are green.
  2. A gate change: `commit-check` skips a push range that starts at a commit outside the protected history, that
     is, a commit from before the Conventional Commits rule (for example `before` = `2e39694`, the initial commit of
     `main`). The start of the protected history must then be defined, for example by a fixed commit in the gate.
  3. `commit-check` checks only the pull request ranges on `main`: for a push to `main` it checks nothing, because
     every commit came through a pull request that was already checked.

  `commit_check.py` is unchanged until the owner decides; the decision is part of Task 160.130.
- **`strict` and merge commits.** A release merge commit on `main` is not on `dev`. With `strict` on, the next release
  pull request is "not up to date" until `main` is merged back into `dev` with a pull request.
- **`allow_update_branch`** is false. With `strict` on, the "Update branch" button in a pull request helps; it is not
  part of Q6 and stays unchanged unless the owner decides otherwise.
- **`delete_branch_on_merge`** is false and stays unchanged (not part of Q6).
