# Keep the API warm

The Render **Free** instance spins down after about 15 minutes of inactivity. The next
request pays a cold start of roughly **20 seconds** before the API answers. That is usually
what "the app is slow" means after a quiet period.

Two ways to fix it.

## Option A — free uptime monitor (recommended)

Use a monitor outside Render. UptimeRobot and cron-job.org both work.

1. Create an HTTP(s) monitor.
2. URL: `https://checkmoto-api.onrender.com/health`
3. Interval: **every 10 minutes** (5 is fine; Render spins down at 15).
4. Expect HTTP 200. Optionally require the keyword `"ok":true`.
5. Alert to your email if it fails twice.

One always-on free service uses about 730 of the 750 free instance hours per month. If you
run other free services in the same workspace, count them before adding more.

## Option B — starter plan

Move the service to **Starter**. It does not spin down, keeps the 1 GB disk, and removes the
cold start entirely. This is the option to pick once real buyers use the app.

## Option C — GitHub Actions

`.github/workflows/keep-warm.yml` pings `/health` every 10 minutes and can also be run
manually from the Actions tab.

Caveat: GitHub's scheduled workflows are best-effort and can be delayed by 5–15 minutes
under load. If a run is delayed past Render's 15-minute idle window, the next request is
still cold. Use the workflow as a fallback, not as the only monitor.

## If the GitHub workflow shows no runs

The workflow is committed at `.github/workflows/keep-warm.yml` and GitHub lists it as active.
Scheduled workflows still will not run until Actions is enabled for the repository and the
workflow has been started once.

1. Open the repository → **Actions**.
2. If GitHub shows an enable prompt, accept it.
3. Select **Keep CheckMoto API warm** → **Run workflow** → **Run workflow**.
4. Confirm the run is green. The five-minute schedule starts after that.

GitHub's scheduler is best-effort: runs can be delayed, and schedules are disabled after 60
days without repository activity. A dedicated uptime monitor is still the reliable option.

Manual dispatch was verified on 1 Dec 2026: two runs completed with `success`. The
five-minute schedule had not produced a `schedule` event yet at the time of writing, so
check the Actions tab after 15–30 minutes. If there are still zero scheduled runs, use an
uptime monitor as the primary and keep this workflow as a backup.

## Verify

1. Leave the API idle for 20 minutes.
2. Time the first request:

```powershell
Measure-Command { Invoke-WebRequest https://checkmoto-api.onrender.com/health -UseBasicParsing }
```

Under two seconds means it stayed warm. Around 20 seconds means it slept.

## Why not ping from the web app

A visitor opening the app would trigger the same cold start they are trying to avoid, and
background pings from every browser would waste quota. Keep the ping server-side or on a
monitor.
