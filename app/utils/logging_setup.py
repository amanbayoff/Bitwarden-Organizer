"""Logging configuration with a defensive redaction filter.

The application never passes secrets to the logger. As defence in depth the
``RedactingFilter`` masks anything that looks like a sensitive key/value pair.
"""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SENSITIVE_RE = re.compile(
    r'("?(?:password|totp|keyValue|number|code|ssn|passportNumber|licenseNumber|notes|value)"?'
    r'\s*[:=]\s*)("[^"]*"|\S+)',
    re.IGNORECASE,
)


def redact(text: str) -> str:
    return _SENSITIVE_RE.sub(r"\1<redacted>", text)


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        red = redact(msg)
        if red != msg:
            record.msg, record.args = red, None
        return True


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> None:
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        if getattr(h, "_bwo", False):
            root.removeHandler(h)
            h.close()  # release the log file handle (Windows file locking)
    handlers: list[logging.Handler] = []
    if log_dir is not None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            fh = RotatingFileHandler(log_dir / "app.log", maxBytes=512_000, backupCount=2, encoding="utf-8")
            handlers.append(fh)
        except OSError:
            pass
    sh = logging.StreamHandler()
    sh.setLevel(logging.WARNING)
    handlers.append(sh)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(RedactingFilter())
        h._bwo = True  # type: ignore[attr-defined]
        root.addHandler(h)
