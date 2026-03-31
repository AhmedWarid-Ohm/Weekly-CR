# Weekly CR (Local CLI)

Local terminal app for polished daily capture and weekly CR export.

## What it does

- Workdays at 3:00 PM: opens a full-screen terminal capture app with queue, editor, and draft review panes.
- Friday at 3:30 PM: opens a weekly review screen before exporting markdown.
- Daily hotkeys focus on keyboard-only flow: `Ctrl+S` add/update, `Ctrl+K` skip, `Ctrl+N` next category, `Ctrl+E` edit, `Ctrl+D` delete, `Ctrl+F` finish.
- Saves data locally in JSON so you can keep full history.
- Keeps raw task wording untouched while improving structure and review quality.

## 1) Setup

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
```

## 2) Configure projects

Edit:

- `config/settings.json`

Update `projects` to your real project names.

## 3) Manual run (test)

```powershell
weekly-cr init
weekly-cr daily
weekly-cr weekly
weekly-cr weekly --review
```

Simulate an entire week with sequential popups (Mon -> Fri daily prompts, then weekly review/export):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\simulate_full_week.ps1
```

Generated files:

- Daily entries: `data/entries.json`
- Weekly markdown: `reports/weekly-cr-YYYY-MM-DD-to-YYYY-MM-DD.md`

## 4) Register scheduled tasks (Windows)

Run PowerShell as your current user:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\register_tasks.ps1
```

This creates:

- `WeeklyCR-DailyPrompt` (Mon-Fri at 3:00 PM)
- `WeeklyCR-WeeklySummary` (Fri at 3:30 PM)

By design, missed runs are skipped (no catch-up).

The popup launcher defaults to a standalone PowerShell window so it does not attach to or destabilize an existing Windows Terminal session. If you explicitly want Windows Terminal, run `run_daily.ps1` or `run_weekly.ps1` with `-TerminalHost WindowsTerminal`.
The launchers also initialize UTF-8 console encoding before the app starts so the TUI and weekly review render cleanly on Windows.

## 5) Future AI formatting integration

`config/settings.json` already includes:

- `ai_formatting.enabled`
- `ai_formatting.provider`
- `ai_formatting.api_token_env`
- `ai_formatting.template`

The app currently stays fully local and preserves your raw updates. The config remains available if you decide to add an optional AI formatting layer later.
