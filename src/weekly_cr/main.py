from __future__ import annotations

import argparse
from datetime import date, datetime
from uuid import uuid4

from rich.console import Console
from rich.panel import Panel

from weekly_cr.config import (
    CONFIG_FILE,
    ENTRIES_FILE,
    REPORTS_DIR,
    ensure_app_layout,
    load_config,
    write_default_config,
)
from weekly_cr.git_reader import GitCommit, read_commits_for_date, read_commits_for_week, read_uncommitted_changes
from weekly_cr.models import TaskEntry
from weekly_cr.report import build_weekly_markdown, current_workweek, write_daily_report, write_weekly_report
from weekly_cr.standup import build_daily_standup, build_weekly_standup
from weekly_cr.storage import append_entries, entries_in_range, load_entries
from weekly_cr.ui import collect_daily_tasks, render_daily_summary, review_weekly_report


def _parse_iso_date(raw: str, flag_name: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise SystemExit(f"{flag_name} must be in YYYY-MM-DD format.") from error


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weekly-cr",
        description="Capture daily work updates and generate weekly CR markdown.",
    )

    subparsers = parser.add_subparsers(dest="command")

    init_parser = subparsers.add_parser("init", help="Create default config/data files.")
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing config with defaults.",
    )

    daily_parser = subparsers.add_parser("daily", help="Run the daily task capture prompt.")
    daily_parser.add_argument(
        "--date",
        help="Target date in YYYY-MM-DD (defaults to today).",
    )

    weekly_parser = subparsers.add_parser("weekly", help="Generate this week's markdown report.")
    weekly_parser.add_argument(
        "--week-of",
        help="Any date inside the target week in YYYY-MM-DD (defaults to today).",
    )
    weekly_parser.add_argument(
        "--review",
        action="store_true",
        help="Open the interactive weekly review/export screen before writing the report.",
    )

    auto_parser = subparsers.add_parser(
        "auto-daily",
        help="Read today's git commits from watched repos and auto-save tasks + print standup.",
    )
    auto_parser.add_argument(
        "--date",
        help="Target date in YYYY-MM-DD (defaults to today).",
    )
    auto_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be saved without actually saving.",
    )

    standup_parser = subparsers.add_parser(
        "standup",
        help="Print the standup message for today (or Friday weekly recap).",
    )
    standup_parser.add_argument(
        "--date",
        help="Target date in YYYY-MM-DD (defaults to today).",
    )
    standup_parser.add_argument(
        "--weekly",
        action="store_true",
        help="Print the full weekly recap (use on Fridays).",
    )

    return parser


def _handle_init(console: Console, force: bool) -> None:
    ensure_app_layout()
    config_path = write_default_config(force=force)
    console.print(f"[green]Config ready:[/green] {config_path}")
    console.print(f"[green]Data store:[/green] {ENTRIES_FILE}")
    console.print("Edit the projects list in your config, then run [bold]weekly-cr daily[/bold].")


def _handle_daily(console: Console, raw_date: str | None) -> None:
    app_config = load_config()
    target_date = _parse_iso_date(raw_date, "--date") if raw_date else date.today()

    tasks = collect_daily_tasks(console, target_date, app_config.categories())
    render_daily_summary(console, tasks)

    saved_count = append_entries(tasks)
    if saved_count:
        console.print(f"\n[bold green]Saved {saved_count} task(s).[/bold green]")
    else:
        console.print("\n[yellow]Nothing was saved.[/yellow]")


def _handle_weekly(console: Console, raw_week_of: str | None, review: bool) -> None:
    app_config = load_config()
    reference = _parse_iso_date(raw_week_of, "--week-of") if raw_week_of else date.today()
    start, end = current_workweek(reference)

    week_entries = entries_in_range(start, end)
    if review:
        decision = review_weekly_report(start, end, week_entries, app_config.categories())
        if not decision or not decision.export_requested:
            console.print("[yellow]Weekly review closed without exporting.[/yellow]")
            return

    markdown = build_weekly_markdown(
        entries=week_entries,
        start=start,
        end=end,
        ordered_categories=app_config.categories(),
    )
    report_path = write_weekly_report(markdown, start, end)
    if report_path is not None:
        console.print(
            Panel.fit(
                f"Weekly report generated\n[bold]{report_path}[/bold]",
                title="Weekly CR",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel.fit(
                "Weekly markdown generated, but the report file could not be written.\n"
                "Check permissions on the reports directory.",
                title="Weekly CR",
                border_style="yellow",
            )
        )
    console.print("\n[bold]Copy/Paste Output:[/bold]")
    console.print(markdown, markup=False)

    if app_config.ai_formatting.enabled:
        console.print(
            f"[dim]AI formatting is enabled in config (provider: {app_config.ai_formatting.provider}). "
            "API integration is the next implementation step.[/dim]"
        )


def _format_task_description(commit: GitCommit) -> str:
    """Formate le message de commit en description claire et lisible."""
    from pathlib import Path as _Path

    # Nettoie le message : capitalize, retire les préfixes techniques type "scope:"
    msg = commit.message.strip()
    if ":" in msg:
        prefix, rest = msg.split(":", 1)
        # Si le préfixe contient un slash (ex: auth/webhook) on le simplifie
        prefix_clean = prefix.replace("/", " › ").strip()
        msg = f"{prefix_clean} : {rest.strip().capitalize()}"
    else:
        msg = msg.capitalize()

    # Fichiers modifiés
    if commit.changed_files:
        files = [_Path(f).name for f in commit.changed_files]
        n = len(files)
        if n <= 3:
            files_str = ", ".join(files)
        else:
            files_str = ", ".join(files[:3]) + f" (+{n - 3} autres)"
        return f"{msg}  —  {n} fichier(s) : {files_str}"

    return msg


def _notify_windows(title: str, message: str, duration_seconds: int = 6) -> None:
    """Affiche une notification Windows (bulle système)."""
    import subprocess
    ms = duration_seconds * 1000
    sleep = duration_seconds + 1
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        "$n.Icon = [System.Drawing.SystemIcons]::Information; "
        "$n.Visible = $true; "
        f"$n.ShowBalloonTip({ms}, '{title}', '{message}', 'Info'); "
        f"Start-Sleep -Seconds {sleep}; "
        "$n.Dispose()"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _handle_auto_daily(console: Console, raw_date: str | None, dry_run: bool) -> None:
    from datetime import timedelta
    app_config = load_config()
    if raw_date:
        target_date = _parse_iso_date(raw_date, "--date")
    else:
        # Par défaut : hier (le standup du matin parle du travail de la veille)
        yesterday = date.today() - timedelta(days=1)
        while yesterday.weekday() >= 5:  # skip week-end
            yesterday -= timedelta(days=1)
        target_date = yesterday
    author = app_config.git_author or None

    if not app_config.watched_repos:
        console.print(
            "[yellow]Aucun repo configuré dans watched_repos.[/yellow]\n"
            f"Édite [bold]{CONFIG_FILE}[/bold] et ajoute tes projets dans la liste watched_repos."
        )
        return

    new_tasks: list[TaskEntry] = []
    commits_by_project: dict[str, list[GitCommit]] = {}
    uncommitted_by_project: dict[str, list[str]] = {}

    for repo in app_config.watched_repos:
        try:
            commits = read_commits_for_date(repo.path, target_date, author=author)
        except (FileNotFoundError, RuntimeError) as err:
            console.print(f"[red][{repo.project}] Erreur git : {err}[/red]")
            continue

        if not commits:
            console.print(f"[dim][{repo.project}] Aucun commit le {target_date}.[/dim]")
            continue

        commits_by_project[repo.project] = commits
        console.print(f"[green][{repo.project}] {len(commits)} commit(s) trouvé(s).[/green]")

        # Fichiers modifiés non commités
        try:
            uncommitted = read_uncommitted_changes(repo.path)
            if uncommitted:
                uncommitted_by_project[repo.project] = uncommitted
                from pathlib import Path as _Path
                names = [_Path(f).name for f in uncommitted[:5]]
                extra = len(uncommitted) - 5
                summary = ", ".join(names) + (f" +{extra} autres" if extra > 0 else "")
                console.print(f"[yellow][{repo.project}] {len(uncommitted)} fichier(s) non commité(s) : {summary}[/yellow]")
        except (FileNotFoundError, RuntimeError):
            pass

        for commit in commits:
            desc = _format_task_description(commit)
            entry = TaskEntry(
                entry_id=str(uuid4()),
                date=target_date.isoformat(),
                project=repo.project,
                description=desc,
                created_at=datetime.now().isoformat(timespec="seconds"),
            )
            new_tasks.append(entry)

    if not new_tasks:
        console.print("[yellow]Rien à sauvegarder.[/yellow]")
    elif dry_run:
        console.print(f"\n[bold yellow]--dry-run : {len(new_tasks)} tâche(s) NE SERONT PAS sauvegardées :[/bold yellow]")
        for task in new_tasks:
            console.print(f"  • [{task.project}] {task.description}")
    else:
        saved = append_entries(new_tasks)
        console.print(f"\n[bold green]{saved} tâche(s) sauvegardées.[/bold green]")

    # Affiche le standup du jour
    standup = build_daily_standup(target_date, new_tasks, commits_by_project, uncommitted_by_project or None)
    console.print("\n" + standup, markup=False)

    # Sauvegarde le CR du jour dans reports/YYYY-MM-DD/cr-daily-YYYY-MM-DD.md
    if not dry_run and new_tasks:
        report_path = write_daily_report(standup, target_date)
        if report_path:
            console.print(f"[dim]Rapport sauvegardé : {report_path}[/dim]")
        _notify_windows(
            title="Weekly CR — Standup prêt",
            message=f"{len(new_tasks)} tâche(s) enregistrée(s) pour le {target_date.strftime('%A %d %B')}.",
            duration_seconds=app_config.notification_duration_seconds,
        )


def _handle_standup(console: Console, raw_date: str | None, weekly: bool) -> None:
    from datetime import timedelta
    app_config = load_config()
    # Par défaut : hier (le standup du matin parle de ce qu'on a fait la veille)
    if raw_date:
        reference = _parse_iso_date(raw_date, "--date")
    else:
        yesterday = date.today() - timedelta(days=1)
        # Si hier c'était samedi ou dimanche, on remonte au vendredi
        while yesterday.weekday() >= 5:
            yesterday -= timedelta(days=1)
        reference = yesterday

    if weekly or reference.weekday() == 4:  # vendredi = 4
        start, end = current_workweek(reference)
        week_entries = entries_in_range(start, end)

        # Tente aussi de lire les commits de la semaine depuis les repos configurés
        commits_by_date_project: dict[str, dict[str, list[GitCommit]]] = {}
        author = app_config.git_author or None
        for repo in app_config.watched_repos:
            try:
                by_date = read_commits_for_week(repo.path, start, end, author=author)
            except (FileNotFoundError, RuntimeError):
                continue
            for iso_date, commits in by_date.items():
                commits_by_date_project.setdefault(iso_date, {})[repo.project] = commits

        standup = build_weekly_standup(start, end, week_entries, commits_by_date_project)
        console.print(standup, markup=False)
    else:
        # Standup journalier basé sur les entrées existantes
        today_entries = [e for e in load_entries() if e.date == reference.isoformat()]

        commits_by_project: dict[str, list[GitCommit]] = {}
        author = app_config.git_author or None
        for repo in app_config.watched_repos:
            try:
                commits = read_commits_for_date(repo.path, reference, author=author)
                if commits:
                    commits_by_project[repo.project] = commits
            except (FileNotFoundError, RuntimeError):
                continue

        standup = build_daily_standup(reference, today_entries, commits_by_project)
        console.print(standup, markup=False)


def run() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    console = Console()

    if not args.command:
        parser.print_help()
        return

    if args.command == "init":
        _handle_init(console, force=args.force)
        return

    if args.command == "daily":
        _handle_daily(console, raw_date=args.date)
        return

    if args.command == "weekly":
        _handle_weekly(console, raw_week_of=args.week_of, review=args.review)
        return

    if args.command == "auto-daily":
        _handle_auto_daily(console, raw_date=args.date, dry_run=args.dry_run)
        return

    if args.command == "standup":
        _handle_standup(console, raw_date=args.date, weekly=args.weekly)
        return

    raise SystemExit(f"Unknown command: {args.command}")


if __name__ == "__main__":
    run()
