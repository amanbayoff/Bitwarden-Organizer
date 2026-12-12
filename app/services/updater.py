"""Update check and delta / full self-update.

This is the ONLY module that talks to the network. It is used only when the user
starts a check or has "check for updates on start" enabled. It sends plain HTTPS
GET requests to GitHub release downloads (no identifiers, no vault data) and only
follows redirects to the GitHub hosts listed in ``ALLOWED_HOSTS``.

Update channel: a JSON manifest per platform (``desktop.json``) on the
``update-channel`` release. A manifest lists the new version, release notes, the full
file and binary deltas (bsdiff) from earlier versions, each with a SHA-256.
The rebuilt executable must match the full file's SHA-256 before it replaces anything.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import re
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

REPO = "amanbayoff/Bitwarden-Organizer"
CHANNEL_TAG = "update-channel"
MANIFEST_URL = f"https://github.com/{REPO}/releases/download/{CHANNEL_TAG}/desktop.json"
ALLOWED_HOSTS = frozenset(
    {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
)
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
USER_AGENT = "BitwardenOrganizer-Updater"
MAX_MANIFEST_BYTES = 256 * 1024
MAX_FILE_BYTES = 512 * 1024 * 1024
TIMEOUT = 20
_SHA = re.compile(r"^[0-9a-f]{64}$")
_VER = re.compile(r"^(\d{1,4})\.(\d{1,4})\.(\d{1,4})$")


class UpdateError(Exception):
    pass


def parse_version(v: str) -> tuple[int, int, int]:
    m = _VER.match(str(v).strip().lstrip("v"))
    if not m:
        raise UpdateError(f"invalid version: {v!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)


@dataclass
class FileRef:
    url: str
    sha256: str
    size: int


@dataclass
class Delta(FileRef):
    from_version: str = ""
    from_sha256: str = ""


@dataclass
class UpdateInfo:
    version: str
    notes: dict[str, list[str]]
    full: FileRef
    deltas: list[Delta] = field(default_factory=list)
    date: str = ""

    def notes_for(self, lang: str) -> list[str]:
        return self.notes.get(lang) or self.notes.get("en") or []


def _check_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise UpdateError(f"refused URL outside the update channel: {parts.scheme}://{parts.hostname}")
    return url


def _file_ref(d: Any, cls=FileRef, **extra) -> Any:
    if not isinstance(d, dict):
        raise UpdateError("malformed manifest entry")
    url, sha, size = d.get("url"), str(d.get("sha256", "")).lower(), d.get("size")
    if (
        not isinstance(url, str)
        or not _SHA.match(sha)
        or not isinstance(size, int)
        or not 0 < size <= MAX_FILE_BYTES
    ):
        raise UpdateError("malformed manifest entry")
    return cls(_check_url(url), sha, size, **extra)


def parse_manifest(data: bytes | str, platform: str = "windows-x64") -> UpdateInfo:
    try:
        doc = json.loads(data)
    except ValueError as exc:
        raise UpdateError("the update manifest is not valid JSON") from exc
    if not isinstance(doc, dict) or doc.get("schema") != 1 or doc.get("platform") != platform:
        raise UpdateError("unexpected update manifest")
    version = str(doc.get("version", ""))
    parse_version(version)
    raw_notes = doc.get("notes") if isinstance(doc.get("notes"), dict) else {}
    notes = {k: [str(x) for x in v] for k, v in raw_notes.items() if isinstance(v, list)}
    deltas = []
    for d in doc.get("deltas") or []:
        fv, fs = str(d.get("from", "")) if isinstance(d, dict) else "", ""
        if isinstance(d, dict):
            fs = str(d.get("from_sha256", "")).lower()
        parse_version(fv)
        if not _SHA.match(fs):
            raise UpdateError("malformed manifest entry")
        deltas.append(_file_ref(d, Delta, from_version=fv, from_sha256=fs))
    return UpdateInfo(version, notes, _file_ref(doc.get("full")), deltas, str(doc.get("date", "")))


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener() -> urllib.request.OpenerDirector:
    ctx = ssl.create_default_context()
    return urllib.request.build_opener(_SafeRedirect(), urllib.request.HTTPSHandler(context=ctx))


def http_get(url: str, max_bytes: int, progress=None) -> bytes:
    """GET with host allow-list, size limit and optional progress(done, total)."""
    # _check_url enforces https:// and the GitHub host allow-list before any request.
    req = urllib.request.Request(  # noqa: S310
        _check_url(url), headers={"User-Agent": USER_AGENT, "Accept": "*/*"}
    )
    try:
        with _opener().open(req, timeout=TIMEOUT) as resp:
            _check_url(resp.geturl())
            total = int(resp.headers.get("Content-Length") or 0)
            if total > max_bytes:
                raise UpdateError("download is larger than expected")
            chunks, done = [], 0
            while True:
                block = resp.read(256 * 1024)
                if not block:
                    break
                done += len(block)
                if done > max_bytes:
                    raise UpdateError("download is larger than expected")
                chunks.append(block)
                if progress:
                    progress(done, total)
            return b"".join(chunks)
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError(f"network error: {type(exc).__name__}") from exc


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(current_version: str, fetch=http_get, url: str = MANIFEST_URL) -> UpdateInfo | None:
    """Return the update if the channel offers a newer version, else None."""
    info = parse_manifest(fetch(url, MAX_MANIFEST_BYTES))
    return info if is_newer(info.version, current_version) else None


def choose_delta(info: UpdateInfo, current_version: str, current_sha256: str) -> Delta | None:
    for d in info.deltas:
        if d.from_version == current_version and d.from_sha256 == current_sha256:
            return d
    return None


@dataclass
class Download:
    data: bytes
    used_delta: bool
    downloaded: int


def build_new_file(
    info: UpdateInfo, current: bytes, current_version: str, fetch=http_get, progress=None
) -> Download:
    """Download the delta (or the full file) and return the verified new file."""
    delta = choose_delta(info, current_version, sha256(current))
    if delta is not None:
        try:
            import bsdiff4

            patch = fetch(delta.url, delta.size, progress)
            if sha256(patch) != delta.sha256:
                raise UpdateError("delta checksum mismatch")
            new = bsdiff4.patch(current, patch)
            if sha256(new) == info.full.sha256:
                return Download(new, True, len(patch))
            log.warning("Delta result did not match, downloading the full file")
        except UpdateError as exc:
            log.warning("Delta update failed (%s); downloading the full file", exc)
        except Exception as exc:  # noqa: BLE001 - corrupt patch etc. -> full download
            log.warning("Delta update failed (%s); downloading the full file", type(exc).__name__)
    data = fetch(info.full.url, info.full.size, progress)
    if sha256(data) != info.full.sha256:
        raise UpdateError("checksum mismatch: the downloaded file is damaged")
    return Download(data, False, len(data))


# ---------------------------------------------------------------- installation
def current_executable() -> Path | None:
    """The running EXE when frozen by PyInstaller on Windows, else None."""
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        return Path(sys.executable)
    return None


def can_self_update() -> bool:
    exe = current_executable()
    return exe is not None and os.access(exe.parent, os.W_OK)


def install(exe: Path, new_data: bytes) -> Path:
    """Replace ``exe`` with ``new_data``; the old file is kept as ``.old`` until next start.

    Windows allows renaming (not overwriting) a running executable, so the running
    file is moved aside first. On any failure the original file is restored.
    """
    exe = Path(exe)
    fd, tmp = tempfile.mkstemp(prefix=".bwo-update-", suffix=".exe", dir=exe.parent)
    old = exe.with_name(exe.name + ".old")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(new_data)
            fh.flush()
            os.fsync(fh.fileno())
        if Path(tmp).read_bytes() != new_data:
            raise UpdateError("written file differs")
        with contextlib.suppress(FileNotFoundError):
            old.unlink()
        os.replace(exe, old)
        try:
            os.replace(tmp, exe)
        except BaseException:
            os.replace(old, exe)
            raise
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    return exe


def cleanup_previous(exe: Path | None = None) -> None:
    exe = exe or current_executable()
    if exe is None:
        return
    with contextlib.suppress(OSError):
        Path(str(exe) + ".old").unlink()
    for p in exe.parent.glob(".bwo-update-*.exe"):
        with contextlib.suppress(OSError):
            p.unlink()


def restart(exe: Path, previous_version: str) -> None:
    subprocess.Popen([str(exe), "--updated-from", previous_version], close_fds=True)


# ------------------------------------------------------------------- changelog
def load_changelog(platform: str = "desktop") -> list[dict[str, Any]]:
    from app.utils.paths import resource

    try:
        doc = json.loads(resource("changelog.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in doc.get(platform, []) if isinstance(e, dict) and _VER.match(str(e.get("version", "")))]


def changes_since(previous: str, current: str, platform: str = "desktop") -> list[dict[str, Any]]:
    """Changelog entries newer than ``previous`` and not newer than ``current``."""
    try:
        prev, cur = parse_version(previous), parse_version(current)
    except UpdateError:
        return []
    out = [e for e in load_changelog(platform) if prev < parse_version(e["version"]) <= cur]
    return sorted(out, key=lambda e: parse_version(e["version"]), reverse=True)
