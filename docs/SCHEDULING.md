# Scheduling scrapes (and getting pinged)

*En español: [SCHEDULING.es.md](SCHEDULING.es.md)*

apthunt deliberately has no built-in daemon — your OS already has a great
scheduler, and a scheduled `apthunt scrape` + an ntfy topic gives you a
fully automatic "tell me when something new or cheaper appears" loop.

**Cadence advice:** 1–2 scrapes per day is plenty. Listings move in days,
not minutes, and politeness matters more than freshness. A good setup is
one morning run; add an evening run if your market is hot.

## Windows (Task Scheduler)

GUI route:

1. Start → "Task Scheduler" → **Create Basic Task…**
2. Name: `apthunt scrape` → Trigger: **Daily**, e.g. 07:30.
3. Action: **Start a program**
   - Program/script: `python`
   - Arguments: `apthunt.py scrape`
   - Start in: `C:\path\to\apthunt`   ← important (config.toml lives there)
4. Finish. Right-click the task → Run to test it once.

One-liner route (PowerShell, adjust the path):

```powershell
schtasks /Create /TN "apthunt scrape" /SC DAILY /ST 07:30 `
  /TR "cmd /c cd /d C:\path\to\apthunt && python apthunt.py scrape"
```

Tips:

- In the task's settings, enable "Run task as soon as possible after a
  scheduled start is missed" — laptops sleep.
- Logs: append `>> data\scrape.log 2>&1` inside the `cmd /c "…"` string if
  you want a paper trail.

## Linux / WSL (cron)

```bash
crontab -e
# m h dom mon dow
30 7 * * *  cd /home/you/apthunt && /usr/bin/python3 apthunt.py scrape >> data/scrape.log 2>&1
```

## macOS (launchd, sketch)

cron works on macOS too, but launchd survives reboots more predictably:
create `~/Library/LaunchAgents/com.apthunt.scrape.plist` with a
`ProgramArguments` array of `["/usr/bin/python3", "apthunt.py", "scrape"]`,
`WorkingDirectory` pointing at your clone, and a `StartCalendarInterval`
of `{Hour = 7; Minute = 30;}`, then `launchctl load` it.

## The alert side (ntfy.sh)

1. Install the **ntfy** app (Play Store / App Store), or just open
   `https://ntfy.sh/YOUR-TOPIC` in any browser tab.
2. Choose a topic like `apthunt-ana-k93jx2`. **The topic name is the only
   secret** — anyone who guesses it can read your alerts, so make it long
   and random, and don't put your address in it.
3. `config.toml`:

   ```toml
   [notify]
   ntfy_topic = "apthunt-ana-k93jx2"
   notify_on = ["new", "price_drop"]      # add "removed" if you want those too
   ```

4. Verify the pipe end-to-end:

   ```bash
   apthunt notify-test
   ```

Now the scheduled run pushes only when something actually changed —
no news, no noise. (The very first scrape after setup is the baseline and
never alerts.)

## Self-hosting ntfy (optional)

If you'd rather not use the public ntfy.sh server, ntfy is open source and
trivially self-hostable; point `[notify] server` at your instance.
