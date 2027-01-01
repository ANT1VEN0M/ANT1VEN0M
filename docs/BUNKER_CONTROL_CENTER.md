# Bunker Control Center

Central, read-only health monitoring for the ten Bunker repositories. It runs on GitHub Actions in the existing `ANT1VEN0M/ANT1VEN0M` profile repository; no VPS or new paid service is required.

## What it does

- Checks the latest GitHub Actions run on each repository's default branch.
- Reads each repository's latest published GitHub release.
- Writes the shared machine-readable snapshot to `status/bunker-status.json`.
- Sends Telegram alerts for newly observed critical workflow failures.
- Produces `reports/weekly/latest.md` and sends a weekly Telegram summary.
- Keeps a small set of already-notified run IDs in the status JSON to avoid repeated alerts.

The collector does not modify any of the ten monitored repositories. It does not expose or read secret values.

## Telegram setup

Telegram integration is optional. Add these two **Actions repository secrets** in
**ANT1VEN0M/ANT1VEN0M → Settings → Secrets and variables → Actions → New repository secret**:

- `BUNKER_TELEGRAM_BOT_TOKEN` — token of the existing admin bot.
- `BUNKER_TELEGRAM_CHAT_ID` — private chat ID or group ID where technical alerts should arrive.

Do not put either value in source code, issues, commits, or chat messages. The bot must be allowed to send messages to the target chat. If either secret is absent, collection and weekly Markdown report generation still work; Telegram delivery is skipped.

## Schedule

- Hourly: project health collection and new critical-failure alerts.
- Monday 09:00 UTC: weekly report plus the regular health collection.
- Manual: run **Actions → Bunker Control Center → Run workflow**.

## Status meanings

- `healthy`: latest default-branch workflow run succeeded.
- `critical`: latest default-branch workflow run failed, timed out, or requires action.
- `running`: latest run is still in progress.
- `warning`: latest run completed with a non-success conclusion other than a critical failure.
- `no_runs`: no Actions runs were found.
- `unknown`: GitHub API lookup failed; this is not silently treated as healthy.

A failed workflow is reported, not automatically rerun. Existing safeguards and release pipelines are left untouched.
