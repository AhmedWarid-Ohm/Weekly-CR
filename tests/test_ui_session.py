from __future__ import annotations

import unittest
from datetime import date

from weekly_cr.ui import DailyCaptureSession


class DailyCaptureSessionTests(unittest.TestCase):
    def test_add_update_and_delete_entry_flow(self) -> None:
        session = DailyCaptureSession(date(2026, 3, 31), ["MPF", "OHMDESK", "Non-project"])

        action, created = session.add_or_update("Investigated popup crash")
        self.assertEqual(action, "added")
        self.assertEqual(created.project, "MPF")
        self.assertEqual(session.category_status(0), "active")
        self.assertEqual(session.category_status(1), "pending")

        editable = session.begin_edit(created.entry_id)
        self.assertIsNotNone(editable)
        action, updated = session.add_or_update("Investigated popup crash deeply")
        self.assertEqual(action, "updated")
        self.assertEqual(updated.description, "Investigated popup crash deeply")

        removed = session.delete(created.entry_id)
        self.assertIsNotNone(removed)
        self.assertEqual(session.sorted_entries(), [])

    def test_skip_and_has_session_data(self) -> None:
        session = DailyCaptureSession(date(2026, 3, 31), ["MPF", "OHMDESK", "Non-project"])

        skipped = session.mark_current_skipped()
        self.assertEqual(skipped, "MPF")
        self.assertEqual(session.current_category, "OHMDESK")
        self.assertEqual(session.category_status(0), "skipped")
        self.assertFalse(session.has_session_data())
        self.assertTrue(session.has_session_data("Loose text in editor"))

    def test_entries_are_sorted_by_category_then_timestamp(self) -> None:
        session = DailyCaptureSession(date(2026, 3, 31), ["MPF", "OHMDESK", "Non-project"])

        session.select_category(1)
        _, ohmdesk = session.add_or_update("Second project entry")
        session.select_category(0)
        _, mpf = session.add_or_update("First project entry")

        self.assertEqual([entry.project for entry in session.sorted_entries()], [mpf.project, ohmdesk.project])


if __name__ == "__main__":
    unittest.main()
