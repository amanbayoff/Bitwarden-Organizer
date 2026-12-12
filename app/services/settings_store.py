"""Persistent application settings (local JSON file in the user profile)."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app.core.categorizer import OTHER, Category, default_categories
from app.utils.safe_io import atomic_write_text
from app.version import APP_ID

log = logging.getLogger(__name__)


def config_dir() -> Path:
    override = os.environ.get("BWO_CONFIG_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_ID
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_ID


@dataclass
class Settings:
    confidence_threshold: float = 0.7
    similarity_threshold: float = 0.88
    categories_as_folders: bool = True
    category_folder_prefix: str = ""
    write_report: bool = True
    max_file_mb: int = 512
    language: str = "ru"
    auto_update_check: bool = True
    last_seen_version: str = ""
    categories: list[dict[str, Any]] = field(
        default_factory=lambda: [c.to_dict() for c in default_categories()]
    )

    def category_objects(self) -> list[Category]:
        cats = [Category.from_dict(d) for d in self.categories]
        names = set()
        unique = []
        for c in cats:
            if c.name not in names:
                names.add(c.name)
                unique.append(c)
        if OTHER not in names:
            unique.append(Category(OTHER))
        return unique

    def set_categories(self, cats: list[Category]) -> None:
        self.categories = [c.to_dict() for c in cats]

    def validated(self) -> Settings:
        self.confidence_threshold = min(1.0, max(0.0, float(self.confidence_threshold)))
        self.similarity_threshold = min(1.0, max(0.5, float(self.similarity_threshold)))
        self.max_file_mb = min(4096, max(1, int(self.max_file_mb)))
        self.category_folder_prefix = str(self.category_folder_prefix)[:60]
        self.auto_update_check = bool(self.auto_update_check)
        self.last_seen_version = str(self.last_seen_version)[:20]
        if self.language not in ("ru", "en"):
            self.language = "ru"
        return self


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config_dir() / "settings.json")

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            known = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
            return Settings(**known).validated()
        except (OSError, ValueError, TypeError) as exc:
            log.warning("Settings file unreadable, using defaults (%s)", type(exc).__name__)
            return Settings()

    def save(self, settings: Settings) -> None:
        atomic_write_text(self.path, json.dumps(asdict(settings.validated()), indent=2))
