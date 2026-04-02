from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

from weekly_cr.config import REPORTS_DIR
from weekly_cr.models import TaskEntry


def current_workweek(reference: date) -> tuple[date, date]:
    monday = reference - timedelta(days=reference.weekday())
    friday = monday + timedelta(days=4)
    return monday, friday


@dataclass
class WeeklyReportStats:
    total_updates: int
    category_count: int
    missing_days: list[str]


def weekly_report_categories(entries: Iterable[TaskEntry], ordered_categories: list[str]) -> list[str]:
    grouped: dict[str, list[TaskEntry]] = defaultdict(list)
    for entry in entries:
        grouped[entry.project].append(entry)
    return _ordered_categories(grouped, ordered_categories)


def weekly_report_stats(entries: Iterable[TaskEntry], start: date, end: date) -> WeeklyReportStats:
    week_entries = list(entries)
    seen_days = {entry.date for entry in week_entries}
    missing_days: list[str] = []

    day = start
    while day <= end:
        if day.weekday() < 5 and day.isoformat() not in seen_days:
            missing_days.append(day.strftime("%a %Y-%m-%d"))
        day += timedelta(days=1)

    return WeeklyReportStats(
        total_updates=len(week_entries),
        category_count=len({entry.project for entry in week_entries}),
        missing_days=missing_days,
    )


def build_weekly_markdown(
    entries: Iterable[TaskEntry],
    start: date,
    end: date,
    ordered_categories: list[str],
    focus_category: str | None = None,
) -> str:
    entries_by_category: dict[str, list[TaskEntry]] = defaultdict(list)
    for entry in entries:
        entries_by_category[entry.project].append(entry)

    lines: list[str] = [f"# Weekly CR ({start:%b %d, %Y} - {end:%b %d, %Y})", ""]
    categories = _ordered_categories(entries_by_category, ordered_categories)

    if focus_category:
        categories = [category for category in categories if category == focus_category]

    if not categories:
        if focus_category:
            lines.append(f"No tasks captured for {focus_category} this week.")
        else:
            lines.append("No tasks captured this week.")
        return "\n".join(lines).rstrip() + "\n"

    total_updates = sum(len(entries_by_category[category]) for category in categories)
    if not focus_category:
        category_label = "project" if len(categories) == 1 else "projects"
        update_label = "update" if total_updates == 1 else "updates"
        lines.append(f"{total_updates} {update_label} across {len(categories)} {category_label}.")
        lines.append("")

    for category in categories:
        lines.append(f"## {category}")
        category_entries = sorted(
            entries_by_category[category],
            key=lambda item: (item.date, item.created_at),
        )
        for entry in category_entries:
            lines.append(f"- {_format_entry_date(entry.date)}: {entry.description}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_daily_report(markdown: str, target_date: date) -> Path | None:
    day_dir = REPORTS_DIR / target_date.isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    file_path = day_dir / f"cr-daily-{target_date.isoformat()}.md"
    try:
        file_path.write_text(markdown, encoding="utf-8")
        return file_path
    except PermissionError:
        return None


def write_weekly_report(markdown: str, start: date, end: date) -> Path | None:
    # Le rapport hebdo va dans le dossier du vendredi
    friday_dir = REPORTS_DIR / end.isoformat()
    friday_dir.mkdir(parents=True, exist_ok=True)
    file_path = friday_dir / f"cr-weekly-{start.isoformat()}-to-{end.isoformat()}.md"
    try:
        file_path.write_text(markdown, encoding="utf-8")
        return file_path
    except PermissionError:
        fallback_path = friday_dir / (
            f"cr-weekly-{start.isoformat()}-to-{end.isoformat()}-{datetime.now():%H%M%S}.md"
        )
        try:
            fallback_path.write_text(markdown, encoding="utf-8")
            return fallback_path
        except PermissionError:
            return None


def _ordered_categories(
    grouped_entries: dict[str, list[TaskEntry]],
    ordered_categories: list[str],
) -> list[str]:
    ordered = [category for category in ordered_categories if category in grouped_entries]
    extras = sorted(category for category in grouped_entries if category not in ordered)
    return [*ordered, *extras]


def _format_entry_date(raw_date: str) -> str:
    try:
        parsed = date.fromisoformat(raw_date)
    except ValueError:
        return raw_date
    return parsed.strftime("%a %Y-%m-%d")
