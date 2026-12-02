# When a source breaks

Style rules are in [docs/coding-standards.md](/docs/coding-standards.md). This page is only the repair flow.

The monitor does not call a model while pages return a readable price. AI is involved only if you point a coding agent at the issue the monitor opens.

## What counts as broken

Each search ends in one of these states:

| State             | Meaning                                            | Counts as broken?              |
| ----------------- | -------------------------------------------------- | ------------------------------ |
| `absurd`          | The only values were outside the allowed range     | Yes. The value is not stored.  |
| `blocked`         | 403, captcha, Access Denied                        | Yes.                           |
| `empty`           | It opened and found neither a price nor a notice   | Yes.                           |
| `error`           | Timeout or an exception                            | Yes.                           |
| `malformed`       | There was an `R$` that could not be tied to a date | Yes.                           |
| `no_availability` | The page said there is no flight                   | No. The scraper read the page. |
| `ok`              | A price was tied to a date and airports            | No. Resets the counter.        |

`failure_threshold` (default 3) is how many searches in a row in that state it takes. The source then becomes `broken`.

## What the process does

1. Sends a message to `TELEGRAM_ADMIN_CHAT_ID` (or to the main chat).
2. Writes `data/incidents/<date>-<scraper>.json` and the HTML next to it.
3. If `GITHUB_TOKEN` and `GITHUB_REPOSITORY` are set, create the issue `[scraper-broken] <scraper>` with the label `scraper-broken`, or comment if it is already open. Then dispatch the **Repair scraper** workflow (`workflow_dispatch`).

The workflow only opens or comments on the issue. It does not change code and it does not merge. You can start it by hand under Actions → Repair scraper → Run workflow.

When a later search is `ok` or `no_availability` again, the admin is told the source recovered.

## How an agent opens the PR

The issue already includes:

- the scraper id and the status (`blocked`, `malformed`, and so on)
- the command `uv run flight-deals smoke <scraper>`
- the path `flight_deals/scrapers/`
- a clip of the HTML

In Cursor, open a Cloud Agent on this repository pointed at that issue. The ask for the agent is: fix only that scraper, prove it with smoke when the site responds, and open a pull request. You review it. Merging stays manual. The workflow has no contents write permission on purpose.

`blocked` is often the VPS IP, not a stale selector. Try the URL in your browser before accepting a PR that only changes CSS.

## Without a GitHub token

The incident stays on disk and in the log. To open the request later:

```bash
gh workflow run repair-scraper.yml -f scraper=latam -f detail="HTTP 403"
```

That works only after `.github/workflows/repair-scraper.yml` is on the default branch.
