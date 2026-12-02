# Branch protection for main

Changes to `main` should arrive only through a pull request whose checks passed. Rafael should still be able to merge his own pull requests, because GitHub will not let the author approve them.

This repository's automation token could not create the ruleset. Apply it in the GitHub UI, or with a token that has administration on the repository.

## Ruleset that requires a pull request and the CI check

Settings → Rules → Rulesets → New ruleset → New branch ruleset.

- Name: `main is pull request only`
- Enforcement: Active
- Bypass list: empty. Do not add an admin bypass if you want to block direct pushes, including your own.
- Target: branch, include `main`
- Rules:
  - Restrict deletions
  - Block force pushes
  - Require a pull request before merging (do not require approving reviews on this ruleset)
  - Require status checks to pass: `check` and `pull-request-title`

That blocks a direct push to `main` and still lets you merge a green pull request without a second account.

## Optional second ruleset for a review

If you later want a review from someone else, add a second ruleset that requires one approval and add yourself to its bypass list with pull-request bypass. Do not put that requirement on the first ruleset, or your own pull requests cannot be merged.

## API shape

A token with `Administration` can create the first ruleset with `POST /repos/rafaelss95/flight-deals-monitor/rulesets`. The body needs `enforcement: active`, `conditions` matching `refs/heads/main`, and rules `deletion`, `non_fast_forward`, `pull_request` (with `required_approving_review_count: 0`), and `required_status_checks` for `check` and `pull-request-title`. Leave `bypass_actors` empty.
