from __future__ import annotations

import argparse
from datetime import date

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
from weekly_cr.report import build_weekly_markdown, current_workweek, write_weekly_report
from weekly_cr.storage import append_entries, entries_in_range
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

    raise SystemExit(f"Unknown command: {args.command}")


if __name__ == "__main__":
    run()
