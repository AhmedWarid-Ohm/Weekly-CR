"""Format standup messages (daily + weekly Friday recap) in French."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from weekly_cr.git_reader import GitCommit
from weekly_cr.models import TaskEntry


_DAYS_FR = {
    0: "Lundi",
    1: "Mardi",
    2: "Mercredi",
    3: "Jeudi",
    4: "Vendredi",
    5: "Samedi",
    6: "Dimanche",
}

_MONTHS_FR = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
    5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
    9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre",
}


def _date_fr(d: date) -> str:
    return f"{_DAYS_FR[d.weekday()]} {d.day} {_MONTHS_FR[d.month]} {d.year}"


def build_daily_standup(
    target_date: date,
    tasks: list[TaskEntry],
    commits_by_project: dict[str, list[GitCommit]],
    uncommitted_by_project: dict[str, list[str]] | None = None,
) -> str:
    """Build the daily standup script to read aloud in the meeting."""
    lines: list[str] = [
        "=" * 56,
        f"  DAILY STANDUP — {_date_fr(target_date).upper()}",
        "=" * 56,
        "",
    ]

    # --- Travail réalisé ---
    if tasks:
        lines.append("Ce que j'ai fait :")
        lines.append("")
        for task in tasks:
            tag = f"[{task.project}] " if task.project else ""
            lines.append(f"  • {tag}{task.description}")
        lines.append("")
    elif commits_by_project:
        lines.append("Ce que j'ai fait :")
        lines.append("")
        for project, commits in commits_by_project.items():
            for commit in commits:
                files = commit.files_summary()
                detail = f"  ({files})" if files else ""
                lines.append(f"  • [{project}] {commit.message}{detail}")
        lines.append("")
    else:
        lines.append("Aucune tâche enregistrée pour cette journée.")
        lines.append("")

    # --- Fichiers en cours (non commités) ---
    if uncommitted_by_project:
        lines.append("En cours (non commité) :")
        lines.append("")
        for project, files in uncommitted_by_project.items():
            from pathlib import Path as _Path
            names = [_Path(f).name for f in files[:5]]
            extra = len(files) - 5
            summary = ", ".join(names) + (f" +{extra} autres" if extra > 0 else "")
            lines.append(f"  • [{project}] {len(files)} fichier(s) modifié(s) : {summary}")
        lines.append("")

    lines.append("Blocages : Aucun pour l'instant.")
    lines.append("")
    lines.append("-" * 56)
    lines.append("")

    return "\n".join(lines)


def build_weekly_standup(
    start: date,
    end: date,
    entries: list[TaskEntry],
    commits_by_date_project: dict[str, dict[str, list[GitCommit]]] | None = None,
) -> str:
    """Build the Friday weekly summary standup.

    commits_by_date_project: {iso_date: {project: [GitCommit]}}
    """
    lines: list[str] = [
        "=" * 56,
        f"  RÉCAP SEMAINE — {_date_fr(start)} → {_date_fr(end)}",
        "=" * 56,
        "",
        "Voici ce sur quoi j'ai travaillé cette semaine :",
        "",
    ]

    by_date: dict[str, list[TaskEntry]] = defaultdict(list)
    for entry in entries:
        by_date[entry.date].append(entry)

    day = start
    while day <= end:
        if day.weekday() < 5:  # lun–ven seulement
            day_label = _DAYS_FR[day.weekday()]
            day_entries = by_date.get(day.isoformat(), [])
            day_commits = (commits_by_date_project or {}).get(day.isoformat(), {})

            lines.append(f"【 {day_label} {day.day}/{day.month} 】")

            if day_entries:
                for entry in day_entries:
                    tag = f"[{entry.project}] " if entry.project else ""
                    lines.append(f"  • {tag}{entry.description}")
            elif day_commits:
                for project, commits in day_commits.items():
                    for commit in commits:
                        files = commit.files_summary()
                        detail = f"  ({files})" if files else ""
                        lines.append(f"  • [{project}] {commit.message}{detail}")
            else:
                lines.append("  (aucune tâche enregistrée)")

            lines.append("")
        day += timedelta(days=1)

    total = len(entries)
    projects = len({e.project for e in entries}) if entries else 0
    lines.append("-" * 56)
    lines.append(f"  Total : {total} tâche(s) sur {projects} projet(s) cette semaine.")
    lines.append("-" * 56)
    lines.append("")

    return "\n".join(lines)
