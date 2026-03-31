from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = PROJECT_ROOT / "config" / "settings.json"
ENTRIES_FILE = PROJECT_ROOT / "data" / "entries.json"
REPORTS_DIR = PROJECT_ROOT / "reports"

DEFAULT_CONFIG = {
    "projects": ["Project A", "Project B"],
    "non_project_label": "Non-project",
    "daily_prompt_time": "15:00",
    "weekly_report_time": "15:30",
    "ai_formatting": {
        "enabled": False,
        "provider": "openai",
        "api_token_env": "WEEKLY_CR_API_TOKEN",
        "template": "weekly-summary-v1",
    },
}


@dataclass
class AiFormattingConfig:
    enabled: bool
    provider: str
    api_token_env: str
    template: str


@dataclass
class AppConfig:
    projects: list[str]
    non_project_label: str
    daily_prompt_time: str
    weekly_report_time: str
    ai_formatting: AiFormattingConfig

    def categories(self) -> list[str]:
        cleaned: list[str] = []
        for project in self.projects:
            name = project.strip()
            if name and name not in cleaned:
                cleaned.append(name)

        non_project = self.non_project_label.strip() or "Non-project"
        if non_project not in cleaned:
            cleaned.append(non_project)
        return cleaned


def ensure_app_layout() -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    ENTRIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if not ENTRIES_FILE.exists():
        ENTRIES_FILE.write_text('{"entries": []}\n', encoding="utf-8")


def write_default_config(force: bool = False) -> Path:
    ensure_app_layout()
    if CONFIG_FILE.exists() and not force:
        return CONFIG_FILE

    CONFIG_FILE.write_text(
        json.dumps(DEFAULT_CONFIG, indent=2) + "\n",
        encoding="utf-8",
    )
    return CONFIG_FILE


def load_config() -> AppConfig:
    ensure_app_layout()
    if not CONFIG_FILE.exists():
        write_default_config()

    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        user_config = json.load(file)

    merged = dict(DEFAULT_CONFIG)
    merged.update(user_config)

    ai_merged = dict(DEFAULT_CONFIG["ai_formatting"])
    ai_merged.update(user_config.get("ai_formatting", {}))

    ai_cfg = AiFormattingConfig(
        enabled=bool(ai_merged.get("enabled", False)),
        provider=str(ai_merged.get("provider", "openai")),
        api_token_env=str(ai_merged.get("api_token_env", "WEEKLY_CR_API_TOKEN")),
        template=str(ai_merged.get("template", "weekly-summary-v1")),
    )

    return AppConfig(
        projects=[str(project) for project in merged.get("projects", [])],
        non_project_label=str(merged.get("non_project_label", "Non-project")),
        daily_prompt_time=str(merged.get("daily_prompt_time", "15:00")),
        weekly_report_time=str(merged.get("weekly_report_time", "15:30")),
        ai_formatting=ai_cfg,
    )
