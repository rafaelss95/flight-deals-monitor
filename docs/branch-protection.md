# Branch protection for main

Changes to `main` should arrive only through a pull request whose checks passed and that the repository owner approved. The author of a pull request cannot approve it. There is no bypass for that review.

This repository's automation token could not create the ruleset. Apply it in the GitHub UI, or with a token that has administration on the repository.

## Code owners

`.github/CODEOWNERS` names the repository owner for every path. The ruleset below requires that owner's review.

## Ruleset

Settings → Rules → Rulesets → New ruleset → New branch ruleset.

- Name: `main requires owner approval`
- Enforcement: Active
- Bypass list: empty. Do not add an admin bypass.
- Target: branch, include `main`
- Rules:
  - Restrict deletions
  - Block force pushes
  - Require a pull request before merging
  - Require 1 approving review
  - Require review from code owners
  - Require status checks to pass: `check` and `pull-request-title`

A green pull request still waits for the owner. GitHub does not count the author's own review.

## API shape

A token with `Administration` can create the ruleset with `POST /repos/rafaelss95/flight-deals-monitor/rulesets`. The body needs `enforcement: active`, `conditions` matching `refs/heads/main`, and `bypass_actors` empty. The rules are `deletion`, `non_fast_forward`, `pull_request` (with `required_approving_review_count: 1` and `require_code_owner_review: true`), and `required_status_checks` for `check` and `pull-request-title`.
