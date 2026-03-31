from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from textwrap import shorten
from uuid import uuid4

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Resize
from textual.screen import ModalScreen
from textual.widgets import Footer, OptionList, Static, TextArea
from textual.widgets.option_list import Option

from weekly_cr.models import TaskEntry
from weekly_cr.report import (
    WeeklyReportStats,
    build_weekly_markdown,
    weekly_report_categories,
    weekly_report_stats,
)


MIN_WIDTH = 110
MIN_HEIGHT = 32


@dataclass
class WeeklyReviewDecision:
    export_requested: bool


class DailyCaptureSession:
    def __init__(self, target_date: date, categories: list[str]) -> None:
        self.target_date = target_date
        self.categories = categories
        self.entries: list[TaskEntry] = []
        self.current_index = 0
        self.editing_entry_id: str | None = None
        self.skipped_categories: set[str] = set()

    @property
    def current_category(self) -> str:
        return self.categories[self.current_index]

    def select_category(self, index: int) -> None:
        self.current_index = max(0, min(index, len(self.categories) - 1))

    def move_current(self, step: int) -> None:
        self.select_category(self.current_index + step)

    def begin_edit(self, entry_id: str) -> TaskEntry | None:
        entry = self.get_entry(entry_id)
        if entry is None:
            return None

        self.editing_entry_id = entry_id
        self.select_category(self.categories.index(entry.project))
        return entry

    def add_or_update(self, description: str) -> tuple[str, TaskEntry]:
        cleaned = description.strip()
        if not cleaned:
            raise ValueError("Write a task before saving it.")

        category = self.current_category
        self.skipped_categories.discard(category)

        if self.editing_entry_id:
            entry = self.get_entry(self.editing_entry_id)
            if entry is None:
                self.editing_entry_id = None
                raise ValueError("The selected draft no longer exists.")
            entry.project = category
            entry.description = cleaned
            action = "updated"
            self.editing_entry_id = None
            return action, entry

        entry = TaskEntry(
            entry_id=str(uuid4()),
            date=self.target_date.isoformat(),
            project=category,
            description=cleaned,
            created_at=datetime.now().isoformat(timespec="seconds"),
        )
        self.entries.append(entry)
        return "added", entry

    def delete(self, entry_id: str) -> TaskEntry | None:
        for index, entry in enumerate(self.entries):
            if entry.entry_id == entry_id:
                removed = self.entries.pop(index)
                if self.editing_entry_id == entry_id:
                    self.editing_entry_id = None
                return removed
        return None

    def mark_current_skipped(self) -> str:
        category = self.current_category
        self.skipped_categories.add(category)
        if self.current_index < len(self.categories) - 1:
            self.current_index += 1
        return category

    def get_entry(self, entry_id: str) -> TaskEntry | None:
        return next((entry for entry in self.entries if entry.entry_id == entry_id), None)

    def category_status(self, index: int) -> str:
        category = self.categories[index]
        has_entries = any(entry.project == category for entry in self.entries)
        if index == self.current_index:
            return "active"
        if category in self.skipped_categories and not has_entries:
            return "skipped"
        if has_entries:
            return "done"
        return "pending"

    def category_count(self, category: str) -> int:
        return sum(1 for entry in self.entries if entry.project == category)

    def sorted_entries(self) -> list[TaskEntry]:
        return sorted(self.entries, key=lambda item: (item.project, item.created_at))

    def has_session_data(self, buffered_text: str = "") -> bool:
        return bool(self.entries or buffered_text.strip())


class ConfirmScreen(ModalScreen[bool]):
    CSS = """
    ConfirmScreen {
        align: center middle;
        background: #040608 82%;
    }

    #confirm-dialog {
        width: 68;
        max-width: 92;
        border: round #f7b955;
        background: #0d1318;
        padding: 1 2;
    }

    .confirm-title {
        color: #f7b955;
        text-style: bold;
        margin-bottom: 1;
    }

    .confirm-body {
        color: #e6f1ff;
        margin-bottom: 1;
    }

    .confirm-help {
        color: #8eabbf;
    }
    """

    BINDINGS = [
        Binding("y", "confirm", "Discard"),
        Binding("n", "cancel", "Stay"),
        Binding("escape", "cancel", "Stay"),
    ]

    def __init__(self, title: str, body: str) -> None:
        super().__init__()
        self.title = title
        self.body = body

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static(self.title, classes="confirm-title"),
            Static(self.body, classes="confirm-body"),
            Static("Press Y to discard or N to stay in the app.", classes="confirm-help"),
            id="confirm-dialog",
        )

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


COMMON_CSS = """
Screen {
    background: #06090d;
    color: #d8f0de;
}

#titlebar {
    dock: top;
    height: 3;
    padding: 1 2;
    background: #0e141a;
    color: #7cff62;
    border-bottom: heavy #1a7748;
    text-style: bold;
}

#body {
    height: 1fr;
}

.panel {
    border: round #1f6c48;
    background: #0b1117;
    padding: 1;
}

.section-title {
    color: #2ad1c9;
    text-style: bold;
    margin-bottom: 1;
}

OptionList {
    background: transparent;
    border: none;
    color: #d8f0de;
}

OptionList > .option-list--option-highlighted {
    background: #12311e;
    color: #f6fff8;
}

TextArea {
    background: #08110d;
    color: #effcf1;
    border: round #2ad1c9;
}

#status {
    dock: bottom;
    height: 3;
    padding: 1 2;
    background: #0e141a;
    color: #9ff27c;
    border-top: solid #163223;
}

#size-warning {
    layer: overlay;
    dock: top;
    width: 1fr;
    height: 1fr;
    content-align: center middle;
    padding: 2 4;
    background: #05080c 92%;
    color: #ffe08a;
    border: heavy #f7b955;
    text-style: bold;
}

Footer {
    background: #0e141a;
    color: #d8f0de;
}
"""


class DailyCaptureApp(App[list[TaskEntry] | None]):
    CSS = (
        COMMON_CSS
        + """
    #queue-panel {
        width: 30;
    }

    #capture-panel {
        width: 1fr;
        min-width: 42;
    }

    #drafts-panel {
        width: 38;
    }

    #composer-hint,
    #draft-meta {
        color: #8eabbf;
        margin-top: 1;
    }
    """
    )

    BINDINGS = [
        Binding("ctrl+s", "save_task", "Add / Update"),
        Binding("ctrl+n", "next_category", "Next"),
        Binding("ctrl+p", "previous_category", "Back"),
        Binding("ctrl+k", "skip_category", "Skip"),
        Binding("ctrl+e", "edit_selected", "Edit"),
        Binding("ctrl+d", "delete_selected", "Delete"),
        Binding("ctrl+f", "finish_capture", "Finish"),
        Binding("ctrl+q", "request_quit", "Quit"),
    ]

    def __init__(self, target_date: date, categories: list[str]) -> None:
        super().__init__()
        self.target_date = target_date
        self.session = DailyCaptureSession(target_date, categories)

    def compose(self) -> ComposeResult:
        yield Static(
            f"WEEKLY CR // DAILY CAPTURE // {self.target_date:%A, %B %d, %Y}",
            id="titlebar",
        )
        yield Static(
            "Window is too small for the flagship layout.\nResize the popup to at least 110x32 and relaunch.",
            id="size-warning",
        )
        yield Horizontal(
            Vertical(
                Static("Queue", classes="section-title"),
                OptionList(id="categories"),
                id="queue-panel",
                classes="panel",
            ),
            Vertical(
                Static("Capture", classes="section-title"),
                TextArea(
                    soft_wrap=True,
                    show_line_numbers=False,
                    highlight_cursor_line=False,
                    placeholder="Write a raw task update, then press Ctrl+S.",
                    id="editor",
                ),
                Static(
                    "Tab cycles panes. Save keeps your wording exactly as typed.",
                    id="composer-hint",
                ),
                id="capture-panel",
                classes="panel",
            ),
            Vertical(
                Static("Today", classes="section-title"),
                OptionList(id="drafts"),
                Static("No draft selected.", id="draft-meta"),
                id="drafts-panel",
                classes="panel",
            ),
            id="body",
        )
        yield Static("Capture opens on the editor. Add updates, skip categories, then finish.", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#size-warning", Static).display = False
        self._refresh_categories()
        self._refresh_drafts()
        self._sync_category_focus()
        self.query_one("#editor", TextArea).focus()
        self._check_size()

    def on_resize(self, _: Resize) -> None:
        self._check_size()

    @property
    def editor(self) -> TextArea:
        return self.query_one("#editor", TextArea)

    @property
    def categories_list(self) -> OptionList:
        return self.query_one("#categories", OptionList)

    @property
    def drafts_list(self) -> OptionList:
        return self.query_one("#drafts", OptionList)

    def action_save_task(self) -> None:
        try:
            action, entry = self.session.add_or_update(self.editor.text)
        except ValueError as error:
            self._set_status(str(error))
            return

        self.editor.load_text("")
        self._refresh_categories()
        self._refresh_drafts(highlight_entry_id=entry.entry_id)
        self._sync_category_focus()
        self.editor.focus()
        self._set_status(f"{entry.project} {action}.")

    def action_next_category(self) -> None:
        self.session.move_current(1)
        self._refresh_categories()
        self._sync_category_focus()
        self._set_status(f"Moved to {self.session.current_category}.")

    def action_previous_category(self) -> None:
        self.session.move_current(-1)
        self._refresh_categories()
        self._sync_category_focus()
        self._set_status(f"Moved to {self.session.current_category}.")

    def action_skip_category(self) -> None:
        skipped = self.session.mark_current_skipped()
        self._refresh_categories()
        self._sync_category_focus()
        self._set_status(f"{skipped} marked as skipped.")

    def action_edit_selected(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self._set_status("Select a draft on the right before editing it.")
            return

        editable = self.session.begin_edit(entry.entry_id)
        if editable is None:
            self._set_status("That draft is no longer available.")
            return

        self.editor.load_text(editable.description)
        self._refresh_categories()
        self._sync_category_focus()
        self.editor.focus()
        self._set_status(f"Editing draft in {editable.project}.")

    def action_delete_selected(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self._set_status("Select a draft on the right before deleting it.")
            return

        removed = self.session.delete(entry.entry_id)
        if removed is None:
            self._set_status("That draft is already gone.")
            return

        self._refresh_categories()
        self._refresh_drafts()
        self._sync_category_focus()
        self._set_status(f"Removed draft from {removed.project}.")

    def action_finish_capture(self) -> None:
        buffered = self.editor.text.strip()
        if buffered:
            self.push_screen(
                ConfirmScreen(
                    "Finish without the current text?",
                    "The editor still has unsaved text. Discard that text and finish saving the current drafts?",
                ),
                callback=self._handle_finish_confirmation,
            )
            return

        self.exit(self.session.sorted_entries())

    def action_request_quit(self) -> None:
        if not self.session.has_session_data(self.editor.text):
            self.exit(None)
            return

        self.push_screen(
            ConfirmScreen(
                "Discard this capture session?",
                "Closing now will lose every unsaved draft in this popup session.",
            ),
            callback=self._handle_quit_confirmation,
        )

    def _handle_finish_confirmation(self, discard: bool | None) -> None:
        if discard:
            self.exit(self.session.sorted_entries())
        else:
            self._set_status("Finish cancelled. Save or clear the editor first.")

    def _handle_quit_confirmation(self, discard: bool | None) -> None:
        if discard:
            self.exit(None)
        else:
            self._set_status("Quit cancelled.")

    @on(OptionList.OptionHighlighted, "#categories")
    def handle_category_highlight(self, event: OptionList.OptionHighlighted) -> None:
        self.session.select_category(event.option_index)
        self._refresh_categories()
        self._set_status(f"Focused {self.session.current_category}.")

    @on(OptionList.OptionHighlighted, "#drafts")
    def handle_draft_highlight(self, _: OptionList.OptionHighlighted) -> None:
        self._refresh_draft_meta()

    @on(OptionList.OptionSelected, "#drafts")
    def handle_draft_select(self, _: OptionList.OptionSelected) -> None:
        self.action_edit_selected()

    def _refresh_categories(self) -> None:
        category_list = self.categories_list
        category_list.clear_options()
        for index, category in enumerate(self.session.categories):
            status = self.session.category_status(index)
            count = self.session.category_count(category)
            badge = {
                "active": "[bold #7cff62]NOW[/]",
                "done": "[bold #2ad1c9]DONE[/]",
                "skipped": "[bold #f7b955]SKIP[/]",
                "pending": "[dim]WAIT[/]",
            }[status]
            count_label = f"[dim]{count:>2}[/]" if count else "[dim] 0[/]"
            category_list.add_option(Option(f"{badge}  {category}  {count_label}", id=f"category-{index}"))

    def _refresh_drafts(self, highlight_entry_id: str | None = None) -> None:
        drafts_list = self.drafts_list
        drafts_list.clear_options()
        entries = self.session.sorted_entries()
        for entry in entries:
            prompt = f"[bold #2ad1c9]{entry.project}[/]  {shorten(entry.description, width=46, placeholder='...')}"
            drafts_list.add_option(Option(prompt, id=entry.entry_id))

        if drafts_list.option_count:
            highlight_index = 0
            if highlight_entry_id is not None:
                for index, entry in enumerate(entries):
                    if entry.entry_id == highlight_entry_id:
                        highlight_index = index
                        break
            drafts_list.highlighted = highlight_index
        self._refresh_draft_meta()

    def _refresh_draft_meta(self) -> None:
        meta = self.query_one("#draft-meta", Static)
        entry = self._selected_entry()
        if entry is None:
            meta.update("No draft selected.")
            return

        editing = "Editing now. " if self.session.editing_entry_id == entry.entry_id else ""
        meta.update(
            f"{editing}{entry.project}\n{entry.description}\nSaved at {entry.created_at.replace('T', ' ')}"
        )

    def _sync_category_focus(self) -> None:
        if self.categories_list.option_count:
            self.categories_list.highlighted = self.session.current_index

    def _selected_entry(self) -> TaskEntry | None:
        if self.drafts_list.option_count == 0 or self.drafts_list.highlighted is None:
            return None

        option = self.drafts_list.get_option_at_index(self.drafts_list.highlighted)
        if option.id is None:
            return None
        return self.session.get_entry(option.id)

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def _check_size(self) -> None:
        too_small = self.size.width < MIN_WIDTH or self.size.height < MIN_HEIGHT
        self.query_one("#size-warning", Static).display = too_small
        self.query_one("#body", Horizontal).display = not too_small
        self.query_one("#status", Static).display = not too_small


class WeeklyReviewApp(App[WeeklyReviewDecision | None]):
    CSS = (
        COMMON_CSS
        + """
    #filters-panel {
        width: 28;
    }

    #preview-panel {
        width: 1fr;
        min-width: 48;
    }

    #stats-panel {
        width: 34;
    }

    #preview {
        height: 1fr;
    }

    #review-meta {
        color: #8eabbf;
    }
    """
    )

    BINDINGS = [
        Binding("e", "export_report", "Export"),
        Binding("q", "close_review", "Close"),
    ]

    def __init__(
        self,
        start: date,
        end: date,
        entries: list[TaskEntry],
        ordered_categories: list[str],
    ) -> None:
        super().__init__()
        self.start = start
        self.end = end
        self.entries = entries
        self.ordered_categories = ordered_categories
        self.stats: WeeklyReportStats = weekly_report_stats(entries, start, end)
        self.filters = ["All output", *weekly_report_categories(entries, ordered_categories)]
        self.selected_filter = "All output"

    def compose(self) -> ComposeResult:
        yield Static(
            f"WEEKLY CR // REVIEW & EXPORT // {self.start:%b %d} - {self.end:%b %d, %Y}",
            id="titlebar",
        )
        yield Static(
            "Window is too small for weekly review.\nResize the popup to at least 110x32 and relaunch.",
            id="size-warning",
        )
        yield Horizontal(
            Vertical(
                Static("Filters", classes="section-title"),
                OptionList(id="filters"),
                id="filters-panel",
                classes="panel",
            ),
            Vertical(
                Static("Preview", classes="section-title"),
                TextArea(
                    language="markdown",
                    read_only=True,
                    show_cursor=False,
                    soft_wrap=True,
                    highlight_cursor_line=False,
                    id="preview",
                ),
                id="preview-panel",
                classes="panel",
            ),
            Vertical(
                Static("Review", classes="section-title"),
                Static(id="review-meta"),
                id="stats-panel",
                classes="panel",
            ),
            id="body",
        )
        yield Static("Filter the preview on the left. Export always writes the full weekly report.", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#size-warning", Static).display = False
        filters = self.query_one("#filters", OptionList)
        for item in self.filters:
            filters.add_option(Option(item, id=item))
        if filters.option_count:
            filters.highlighted = 0
        self._refresh_preview()
        self._check_size()

    def on_resize(self, _: Resize) -> None:
        self._check_size()

    @on(OptionList.OptionHighlighted, "#filters")
    def handle_filter_highlight(self, event: OptionList.OptionHighlighted) -> None:
        option = event.option
        self.selected_filter = option.id or "All output"
        self._refresh_preview()

    def action_export_report(self) -> None:
        self.exit(WeeklyReviewDecision(export_requested=True))

    def action_close_review(self) -> None:
        self.exit(WeeklyReviewDecision(export_requested=False))

    def _refresh_preview(self) -> None:
        focus_category = None if self.selected_filter == "All output" else self.selected_filter
        preview_text = build_weekly_markdown(
            entries=self.entries,
            start=self.start,
            end=self.end,
            ordered_categories=self.ordered_categories,
            focus_category=focus_category,
        )
        self.query_one("#preview", TextArea).load_text(preview_text)
        self.query_one("#review-meta", Static).update(self._review_meta_text())
        self.query_one("#status", Static).update(
            "Previewing full export." if focus_category is None else f"Previewing {focus_category}."
        )

    def _review_meta_text(self) -> str:
        missing = ", ".join(self.stats.missing_days) if self.stats.missing_days else "None"
        lines = [
            f"Week: {self.start:%b %d} - {self.end:%b %d, %Y}",
            f"Updates: {self.stats.total_updates}",
            f"Projects: {self.stats.category_count}",
            f"Missing days: {missing}",
            "",
            "Export writes the full weekly report, not the current filter.",
        ]
        if self.selected_filter != "All output":
            lines.append(f"Current filter: {self.selected_filter}")
        return "\n".join(lines)

    def _check_size(self) -> None:
        too_small = self.size.width < MIN_WIDTH or self.size.height < MIN_HEIGHT
        self.query_one("#size-warning", Static).display = too_small
        self.query_one("#body", Horizontal).display = not too_small
        self.query_one("#status", Static).display = not too_small


def collect_daily_tasks(console: Console, target_date: date, categories: list[str]) -> list[TaskEntry]:
    del console
    app = DailyCaptureApp(target_date=target_date, categories=categories)
    result = app.run()
    return result or []


def review_weekly_report(
    start: date,
    end: date,
    entries: list[TaskEntry],
    ordered_categories: list[str],
) -> WeeklyReviewDecision | None:
    app = WeeklyReviewApp(
        start=start,
        end=end,
        entries=entries,
        ordered_categories=ordered_categories,
    )
    return app.run()


def render_daily_summary(console: Console, tasks: list[TaskEntry]) -> None:
    if not tasks:
        console.print("[yellow]No tasks were saved from this capture session.[/yellow]")
        return

    counts: dict[str, int] = {}
    for task in tasks:
        counts[task.project] = counts.get(task.project, 0) + 1

    summary = Table(title="Saved Today", show_edge=False, pad_edge=False)
    summary.add_column("Category", style="bold cyan")
    summary.add_column("Updates", justify="right", style="bold green")

    for category, count in counts.items():
        summary.add_row(category, str(count))

    console.print(
        Panel.fit(
            f"{len(tasks)} raw update(s) saved across {len(counts)} category(ies).",
            title="Daily Capture Complete",
            border_style="green",
        )
    )
    console.print(summary)
