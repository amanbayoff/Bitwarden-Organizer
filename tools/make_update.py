"""Build an update manifest (and a bsdiff delta) for a new release.

Usage:
  python tools/make_update.py --platform windows-x64 --version 1.2.0 \
      --new dist/BitwardenOrganizer.exe --asset BitwardenOrganizer.exe \
      [--previous 1.1.0=old/BitwardenOrganizer.exe] --out update-out

Writes into --out:
  desktop.json / android.json                       the manifest (schema 1)
  <stem>-<from>-to-<version>.patch                  the delta, when it pays off

The manifest is published on the release tag ``update-channel``; the EXE/APK
and the patch are assets of the release ``v<version>`` / ``android-v<version>``.
The apps verify every SHA-256 and fall back to the full download if the
rebuilt file does not match, so a bad patch can never install.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "amanbayoff/Bitwarden-Organizer"
PLATFORMS = {
    "windows-x64": ("desktop", "desktop.json", "v"),
    "android": ("android", "android.json", "android-v"),
}
MAX_DELTA_RATIO = 0.8  # a patch larger than this share of the full file is not worth it
ANDROID_MAGIC = b"BWODIFF1"


# Android patches use the bsdiff algorithm with zlib instead of bzip2, so the app can
# apply them with java.util.zip alone (no extra library). Layout:
#   "BWODIFF1" | ctrl_len | diff_len | extra_len | new_size   (int64, bsdiff sign-magnitude)
#   zlib( ctrl || diff || extra ), ctrl = (add, copy, seek) int64 triples
def android_diff(old: bytes, new: bytes) -> bytes:
    import zlib

    import bsdiff4.core as core

    ctrl, diff, extra = core.diff(old, new)
    head = b"".join(core.encode_int64(n) for n in (len(ctrl), len(diff), len(extra), len(new)))
    return ANDROID_MAGIC + head + zlib.compress(ctrl + diff + extra, 9)


def android_patch(old: bytes, patch: bytes) -> bytes:
    import zlib

    import bsdiff4.core as core

    if patch[:8] != ANDROID_MAGIC:
        raise ValueError("not an Android update patch")
    lc, ld, le, size = (core.decode_int64(patch[8 + 8 * i : 16 + 8 * i]) for i in range(4))
    body = zlib.decompress(patch[40:])
    if len(body) != lc + ld + le or lc % 24 or size != ld + le:
        raise ValueError("corrupt patch")
    return core.patch(old, body[:lc], body[lc : lc + ld], body[lc + ld :])


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def notes_for(platform: str, version: str, changelog: Path) -> dict[str, list[str]]:
    key = PLATFORMS[platform][0]
    for entry in json.loads(changelog.read_text(encoding="utf-8"))[key]:
        if entry["version"] == version:
            return {"ru": entry["ru"], "en": entry["en"]}
    raise SystemExit(f"changelog.json has no {key} entry for {version}")


def build(
    platform: str,
    version: str,
    new: bytes,
    asset: str,
    previous: list[tuple[str, bytes]],
    out: Path,
    changelog: Path,
    date: str,
    repo: str = REPO,
) -> dict:
    import bsdiff4

    _, manifest_name, prefix = PLATFORMS[platform]
    base = f"https://github.com/{repo}/releases/download/{prefix}{version}/"
    out.mkdir(parents=True, exist_ok=True)
    deltas = []
    stem = Path(asset).stem.removesuffix(f"-{version}")
    for from_version, old in previous:
        if from_version == version:
            continue
        android = platform == "android"
        patch = android_diff(old, new) if android else bsdiff4.diff(old, new)
        rebuilt = android_patch(old, patch) if android else bsdiff4.patch(old, patch)
        if rebuilt != new:  # never publish a patch that does not rebuild the file
            raise SystemExit(f"patch from {from_version} does not reproduce the new file")
        ratio = len(patch) / len(new)
        print(f"delta {from_version} -> {version}: {len(patch)} bytes ({ratio:.0%} of full)")
        if ratio > MAX_DELTA_RATIO:
            print("  skipped: not smaller enough than the full download")
            continue
        name = f"{stem}-{from_version}-to-{version}.patch"
        (out / name).write_bytes(patch)
        deltas.append(
            {
                "from": from_version,
                "from_sha256": sha256(old),
                "url": base + name,
                "sha256": sha256(patch),
                "size": len(patch),
            }
        )
    manifest = {
        "schema": 1,
        "platform": platform,
        "version": version,
        "date": date,
        "notes": notes_for(platform, version, changelog),
        "full": {"url": base + asset, "sha256": sha256(new), "size": len(new)},
        "deltas": deltas,
    }
    (out / manifest_name).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--android-fixture", type=Path, help="only write the Kotlin test fixture to this path")
    ap.add_argument("--platform", choices=sorted(PLATFORMS))
    ap.add_argument("--version")
    ap.add_argument("--new", type=Path)
    ap.add_argument("--asset", help="asset file name of the full download")
    ap.add_argument("--previous", action="append", default=[], help="VERSION=PATH of an earlier release")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--date", default="")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--changelog", type=Path, default=ROOT / "app" / "resources" / "changelog.json")
    a = ap.parse_args(argv)
    if a.android_fixture:
        write_android_fixture(a.android_fixture)
        return 0
    if not (a.platform and a.version and a.new and a.asset and a.out):
        ap.error("--platform, --version, --new, --asset and --out are required")
    prev = []
    for spec in a.previous:
        v, _, p = spec.partition("=")
        if not p:
            raise SystemExit(f"--previous must be VERSION=PATH, got {spec!r}")
        prev.append((v, Path(p).read_bytes()))
    m = build(a.platform, a.version, a.new.read_bytes(), a.asset, prev, a.out, a.changelog, a.date, a.repo)
    print(json.dumps(m, ensure_ascii=False, indent=2))
    return 0


def write_android_fixture(path: Path) -> None:
    """Synthetic old/new/patch triple for the Kotlin patch tests (tests/fixtures/update_patch.json)."""
    import base64
    import random

    rnd = random.Random(7)  # noqa: S311 - synthetic test data
    old = bytes(rnd.getrandbits(8) for _ in range(20_000))
    new = bytearray(old)
    new[500:900] = bytes(range(256)) + bytes(144)
    new = b"header" + bytes(new[:15_000]) + b"inserted block" * 20 + bytes(new[15_000:])
    patch = android_diff(old, new)
    assert android_patch(old, patch) == new
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    doc = {
        "_note": "SYNTHETIC random bytes for the Android delta-patch tests (tools/make_update.py).",
        "old": b64(old),
        "new": b64(new),
        "patch": b64(patch),
        "new_sha256": sha256(new),
        "old_sha256": sha256(old),
        "patch_sha256": sha256(patch),
    }
    path.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
