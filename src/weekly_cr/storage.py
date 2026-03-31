from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import date

from weekly_cr.config import ENTRIES_FILE, ensure_app_layout
from weekly_cr.models import TaskEntry


def load_entries() -> list[TaskEntry]:
    ensure_app_layout()
    with ENTRIES_FILE.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    entries = raw.get("entries", [])
    parsed = [TaskEntry.from_dict(item) for item in entries]
    parsed.sort(key=lambda item: item.created_at)
    return parsed


def save_entries(entries: list[TaskEntry]) -> None:
    ensure_app_layout()
    payload = {"entries": [entry.to_dict() for entry in entries]}
    with ENTRIES_FILE.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)
        file.write("\n")


def append_entries(new_entries: Iterable[TaskEntry]) -> int:
    existing = load_entries()
    additions = list(new_entries)
    if not additions:
        return 0

    existing.extend(additions)
    existing.sort(key=lambda item: item.created_at)
    save_entries(existing)
    return len(additions)


def entries_in_range(start: date, end: date) -> list[TaskEntry]:
    filtered: list[TaskEntry] = []
    for entry in load_entries():
        try:
            entry_date = date.fromisoformat(entry.date)
        except ValueError:
            continue

        if start <= entry_date <= end:
            filtered.append(entry)

    filtered.sort(key=lambda item: (item.date, item.created_at))
    return filtered
