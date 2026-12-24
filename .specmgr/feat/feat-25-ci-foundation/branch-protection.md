# Branch Protection and Repository Settings

This document holds the procedure and the target state for the GitHub settings of feat-25-ci-foundation (REQ-010 to
REQ-012, REQ-014, ACC-006 to ACC-008, ACC-010). It is plain Markdown, not a specmgr document. `REUSE.toml` covers it
(`.specmgr/**`). The branch model and the release procedure that these settings protect are in the SOP "Release: Branch
Model and Release Procedure" (owner decisions of 2026-12-24, Phase 157).

## Who does what

- The owner (`dfch`, the only collaborator, role admin) approves each change before it is made. Nothing in this
  document is applied without that approval.
- After the approval, the agent or the owner runs the commands. Each command needs admin rights on
  `dfch/biz.dfch.GraphMgr`.
- For each change, the GET output before and after the change goes to the plan's Updates (REQ-012).
- The agent that wrote this document ran GET calls only.

The tasks: 160.110 (settings and the `dev`, `release/*` and tag rulesets), 160.120 (the throwaway pull request),
160.130 (the `main` ruleset, at the first release).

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

Four rulesets. The three branch rulesets have the same rules; they differ only in the name, the condition, `strict`
(false on `main`, owner decision 2 of 2026-12-24) and `do_not_enforce_on_create` (true on `release/*`). The tag
ruleset makes the release tags immutable.

| Field | `dev` | `main` | `release` | `release-tags` |
|---|---|---|---|---|
| `target` | `branch` | `branch` | `branch` | `tag` |
| `enforcement` | `active` | `active` | `active` | `active` |
| `conditions.ref_name.include` | `["~DEFAULT_BRANCH"]` | `["refs/heads/main"]` | `["refs/heads/release/**"]` | `["refs/tags/v*"]` |
| `bypass_actors` | `RepositoryRole` `actor_id` 5 (admin), `bypass_mode` `pull_request` | same | same | none |
| `strict_required_status_checks_policy` | true | **false** | true | (no status checks) |
| `do_not_enforce_on_create` | false | false | **true** | (no status checks) |

The rules of the branch rulesets (owner decisions Q1, Q5, Q6; decision 2 of 2026-12-24 for `strict`):

- `deletion` and `non_fast_forward`: a branch cannot be deleted or force-pushed.
- `pull_request`: `required_approving_review_count` 0, `require_code_owner_review` false,
  `dismiss_stale_reviews_on_push` true, `require_last_push_approval` false, `required_review_thread_resolution` false,
  `allowed_merge_methods` `["merge"]` (Q1).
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
  `release/x.y` for the hotfixes of `x.y`).

The rules of the tag ruleset `release-tags` (`target` `tag`; rule types from the REST reference "Create a repository
ruleset" and "Available rules for rulesets", read on 2026-12-24):

- `deletion`: a `v*` tag cannot be deleted.
- `update` with `update_allows_fetch_and_merge` false: a `v*` tag cannot be moved to another commit (a tag push that
  changes the tag is an update).
- `non_fast_forward`: a forced update of a `v*` tag is blocked as well.
- No `creation` rule: creating a new `v*` tag stays allowed for everyone with write access, which is only the admin
  (`dfch`, the only collaborator; the workflows have `contents: read` and cannot push a tag). A `creation` rule would
  allow the creation only to the bypass actors, but a bypass actor bypasses every rule of the ruleset, so the admin
  could then also move or delete a tag. Without bypass actors the tags are immutable for everyone; a tag made by
  mistake can be removed only after the owner disables the ruleset for that change. If a second person with write
  access joins, a second tag ruleset with only `creation` and the admin bypass (`always`) restricts the creation
  without weakening the immutability.

Bypass: `actor_id` 5 of the type `RepositoryRole` is the admin role (2 is maintain, 4 is write). The REST docs do not
list the ids; the value is confirmed by the ruleset 30049580 of `dfch/biz.dfch.SpecMgr` (GET, `actor_id` 5,
`RepositoryRole`), and by the Terraform GitHub provider documentation. Mode `pull_request` (not `always`): the admin
can merge a pull request with a missing or failed check, but cannot push directly to the branch. With 0 required
approvals, the bypass is needed only when a check fails or does not run.

### The 15 required checks

The check name is the job id of `.github/workflows/ci.yml`, because the jobs have no `name:`. Every job is a required
check except `diagrams`, which stays a report until GitHub issue #22 has rendered `diagrams/uc/*.puml`.

`validate`, `commit-check`, `check-branch-flow`, `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`,
`secret-scan`, `reuse-lint`, `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`, `test-gates`.

`check-branch-flow` (Phase 157) enforces the rule that the rulesets cannot express: a pull request into `main` must
come from a `release/*` branch. On `dev` and `release/*` it always passes for a pull request, so it is required in all
three branch rulesets (the same list everywhere).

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
   15 check names. GitHub lists a check in the ruleset UI only after it ran in the last 7 days; the API accepts the
   name earlier, but a check that never reports blocks the merge.
2. Change the repository settings: merge methods, Actions, CodeQL, Dependabot. Turn on CodeQL **before** the
   `code_scanning` rule: the rule needs CodeQL results for the commit and for the branch that the pull request
   updates. Without the default setup there are no results, and every pull request waits for them. Wait until the
   first CodeQL analysis of `dev` is finished (step 2 check).
3. POST the `dev` ruleset, and together with it the `release` ruleset (step 3b) and the tag ruleset `release-tags`
   (step 3c) (Task 160.110). Neither needs a check run on `main`: `release/*` branches are created from `dev`, so
   `ci.yml` and its 15 jobs are on them from the start, and the tag ruleset has no status checks.
4. Open a throwaway pull request whose failing gate must block the merge (Task 160.120, ACC-006), then close it
   without a merge and delete its branch.
5. Create the `main` ruleset at the first release (Task 160.130, ACC-007): after the release pull request
   `release/0.1` -> `main` is merged (SOP), `ci.yml` is on `main`. Until then `main` holds only "Initial commit".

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

jq empty "${D}/ruleset-dev.json" && jq '.rules[] | select(.type == "required_status_checks")
  | .parameters.required_status_checks | length' "${D}/ruleset-dev.json"   # 15
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-dev.json" --jq '{id, name, enforcement}'
```

Write down the `id` of the answer; it goes to the plan's Updates.

### Step 3b: the `release` ruleset (POST)

The `dev` body with three changes: `name` `release`, `conditions.ref_name.include` `["refs/heads/release/**"]`, and
`do_not_enforce_on_create` true. Make it from the `dev` file, so that the rules stay equal:

```bash
jq '.name = "release" | .conditions.ref_name.include = ["refs/heads/release/**"]
  | (.rules[] | select(.type == "required_status_checks") | .parameters.do_not_enforce_on_create) = true' \
  "${D}/ruleset-dev.json" > "${D}/ruleset-release.json"
jq empty "${D}/ruleset-release.json" && jq '.rules[] | select(.type == "required_status_checks") | .parameters
  | {strict_required_status_checks_policy, do_not_enforce_on_create, n: (.required_status_checks | length)}' \
  "${D}/ruleset-release.json"   # true, true, 15
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release.json" --jq '{id, name, enforcement}'
```

### Step 3c: the tag ruleset `release-tags` (POST)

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

jq empty "${D}/ruleset-release-tags.json"
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-release-tags.json" --jq '{id, name, target, enforcement}'
```

Check at the first release, after `git tag -a v0.1.0` and `git push origin v0.1.0` (SOP): `git push --force origin
<other-commit>:refs/tags/v0.1.0` and `git push origin :refs/tags/v0.1.0` must both be rejected.

### Step 5: the `main` ruleset (POST)

The same body with three changes: `name` `main`, `conditions.ref_name.include` `["refs/heads/main"]`, and
`strict_required_status_checks_policy` false (owner decision 2 of 2026-12-24). Make it from the `dev` file, so that the
other rules stay equal:

```bash
jq '.name = "main" | .conditions.ref_name.include = ["refs/heads/main"]
  | (.rules[] | select(.type == "required_status_checks") | .parameters.strict_required_status_checks_policy) = false' \
  "${D}/ruleset-dev.json" > "${D}/ruleset-main.json"
jq empty "${D}/ruleset-main.json" && jq '.rules[] | select(.type == "required_status_checks") | .parameters
  | {strict_required_status_checks_policy, n: (.required_status_checks | length)}' "${D}/ruleset-main.json"   # false, 15
gh api --method POST "${REPO}/rulesets" --input "${D}/ruleset-main.json" --jq '{id, name, enforcement}'
```

### A later change: read, modify, PUT

PUT replaces the whole ruleset: a field that is not in the body is removed. So read the ruleset, keep the fields that
PUT accepts, change only what is needed, look at the file, then send it. Example: add `diagrams` as a required check
(after issue #22) to the three branch rulesets:

```bash
ADD='["diagrams"]'
for ID in <dev-id> <main-id> <release-id>; do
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

After step 3 (and the same for `release` and `release-tags` after steps 3b and 3c, and for `main` after step 5):

```bash
gh api "${REPO}/rulesets" --jq '.[] | {id, name, enforcement}'
gh api "${REPO}/rulesets/<id>" --jq '{name, target, enforcement, conditions, bypass_actors,
  rules: [.rules[] | {type, parameters}]}'
gh api "${REPO}/rules/branches/dev" --jq '[.[].type]'
```

Expected:

- `enforcement` `active`; `conditions.ref_name.include` `["~DEFAULT_BRANCH"]` (`main`: `["refs/heads/main"]`;
  `release`: `["refs/heads/release/**"]`; `release-tags`: `["refs/tags/v*"]`).
- `bypass_actors`: one entry, `actor_id` 5, `RepositoryRole`, `pull_request` (`release-tags`: none).
- `rules` types: `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`, `code_scanning`; the
  parameters as in the body above, with the 15 contexts; `strict` false only on `main`, `do_not_enforce_on_create`
  true only on `release`. `release-tags`: `deletion`, `update`, `non_fast_forward`.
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

- **The first release to `main` (resolved by owner decision 3 of 2026-12-24).** `main` is only "Initial commit"
  (`2e39694`), an ancestor of `dev`. The old commit "Import GraphMgr design and specs from RelMgr" (`e7c7d12`) is on
  `dev` and not on `main`, and it does not follow Conventional Commits. Before Phase 157, a release pull request into
  `main` and the push run of its merge failed `commit-check` on this commit (`commit-check` on
  `origin/main..origin/dev`: checked 92, failed 1). Since Phase 157, `commit-check` checks only the commits that are
  not yet on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`): everything on those branches was
  checked when its pull request was merged. The same range now gives checked 0, failed 0. So the first release is a
  normal release pull request `release/0.1` -> `main` (SOP) and needs no bypass; push runs on protected branches have
  nothing new to check. The two commits that predate the rule stay (decision 4: no history rewrite).
- **`strict` and merge commits.** A release merge commit on `main` is on no release branch and not on `dev`. With
  `strict` on `main`, the next release pull request would be "not up to date" until `main` is merged into the release
  branch. Therefore `strict` is false on `main` (decision 2); `dev` and `release/*` keep it. `main` is never merged
  back into `dev`: its merge commit adds no content that `release/x.y` does not have, and `release/x.y` is merged back
  into `dev` (SOP).
- **A pull request whose base is changed to `main`.** `ci.yml` runs on `pull_request` with the default activity types
  (`opened`, `synchronize`, `reopened`). If the base of an open pull request is changed later (activity type
  `edited`), no new run starts, and the `check-branch-flow` result of the old base stays on the head commit. To be
  decided by the owner: add `edited` to the `pull_request` types (it also re-runs all jobs when the title or the body
  is edited), or accept it, because only the admin can open and retarget pull requests in this repository.
- **`allow_update_branch`** is false. With `strict` on, the "Update branch" button in a pull request helps; it is not
  part of Q6 and stays unchanged unless the owner decides otherwise.
- **`delete_branch_on_merge`** is false and stays unchanged (not part of Q6).
