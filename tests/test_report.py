from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

from weekly_cr.models import TaskEntry
from weekly_cr.report import build_weekly_markdown, weekly_report_stats, write_weekly_report


class WeeklyReportTests(unittest.TestCase):
    def test_empty_week_uses_clean_template(self) -> None:
        markdown = build_weekly_markdown(
            entries=[],
            start=date(2026, 3, 23),
            end=date(2026, 3, 27),
            ordered_categories=["MPF", "OHMDESK", "Non-project"],
        )

        self.assertIn("# Weekly CR (Mar 23, 2026 - Mar 27, 2026)", markdown)
        self.assertIn("No tasks captured this week.", markdown)
        self.assertNotIn("## Monday", markdown)

    def test_output_is_project_first_and_keeps_non_project_last(self) -> None:
        entries = [
            _entry("1", "2026-03-24", "OHMDESK", "Raw fix one", "2026-03-24T15:00:00"),
            _entry("2", "2026-03-25", "Non-project", "Admin note", "2026-03-25T15:00:00"),
            _entry("3", "2026-03-26", "MPF", "Review pending bug", "2026-03-26T15:00:00"),
        ]

        markdown = build_weekly_markdown(
            entries=entries,
            start=date(2026, 3, 23),
            end=date(2026, 3, 27),
            ordered_categories=["MPF", "OHMDESK", "Non-project"],
        )

        self.assertLess(markdown.index("## MPF"), markdown.index("## OHMDESK"))
        self.assertLess(markdown.index("## OHMDESK"), markdown.index("## Non-project"))
        self.assertIn("- Tue 2026-03-24: Raw fix one", markdown)
        self.assertNotIn("No tasks captured.", markdown)

    def test_focus_category_limits_preview(self) -> None:
        entries = [
            _entry("1", "2026-03-24", "OHMDESK", "Raw fix one", "2026-03-24T15:00:00"),
            _entry("2", "2026-03-25", "MPF", "Review pending bug", "2026-03-25T15:00:00"),
        ]

        markdown = build_weekly_markdown(
            entries=entries,
            start=date(2026, 3, 23),
            end=date(2026, 3, 27),
            ordered_categories=["MPF", "OHMDESK", "Non-project"],
            focus_category="OHMDESK",
        )

        self.assertIn("## OHMDESK", markdown)
        self.assertNotIn("## MPF", markdown)

    def test_stats_report_missing_days(self) -> None:
        entries = [
            _entry("1", "2026-03-23", "OHMDESK", "Monday task", "2026-03-23T15:00:00"),
            _entry("2", "2026-03-27", "MPF", "Friday task", "2026-03-27T15:00:00"),
        ]

        stats = weekly_report_stats(entries, start=date(2026, 3, 23), end=date(2026, 3, 27))

        self.assertEqual(stats.total_updates, 2)
        self.assertEqual(stats.category_count, 2)
        self.assertEqual(
            stats.missing_days,
            ["Tue 2026-03-24", "Wed 2026-03-25", "Thu 2026-03-26"],
        )

    def test_write_weekly_report_returns_none_when_all_paths_fail(self) -> None:
        with patch("pathlib.Path.write_text", side_effect=[PermissionError, PermissionError]):
            report_path = write_weekly_report(
                markdown="# Weekly CR\n",
                start=date(2026, 3, 23),
                end=date(2026, 3, 27),
            )

        self.assertIsNone(report_path)


def _entry(entry_id: str, raw_date: str, project: str, description: str, created_at: str) -> TaskEntry:
    return TaskEntry(
        entry_id=entry_id,
        date=raw_date,
        project=project,
        description=description,
        created_at=created_at,
    )


if __name__ == "__main__":
    unittest.main()
