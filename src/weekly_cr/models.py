from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TaskEntry:
    entry_id: str
    date: str
    project: str
    description: str
    created_at: str

    @classmethod
    def from_dict(cls, data: dict) -> "TaskEntry":
        return cls(
            entry_id=str(data.get("entry_id", "")),
            date=str(data.get("date", "")),
            project=str(data.get("project", "")),
            description=str(data.get("description", "")).strip(),
            created_at=str(data.get("created_at", "")),
        )

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "date": self.date,
            "project": self.project,
            "description": self.description,
            "created_at": self.created_at,
        }
