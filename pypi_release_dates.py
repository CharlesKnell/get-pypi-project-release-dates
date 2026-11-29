# pypi_release_dates.py
# Copyright (c) 2026 Charles Knell
#
# Show the release versions of one or more PyPI projects and the date and time each
# release was first uploaded, using PyPI's JSON Simple API (PEP 691 / PEP 700).
#
# Usage:
#   python pypi_release_dates.py PROJECT [PROJECT ...] [--limit N]
#   python pypi_release_dates.py requests numpy setuptools --limit 5
#
# Requirements: Python 3.8+, plus the "requests" and "packaging" packages
#   (python -m pip install requests packaging)
#
# Features:
#   - Project names are canonicalized, so "PyYAML", "pyyaml" and "zope.interface" /
#     "ZOPE__Interface" all resolve to the right project.
#   - PyPI's own version list (PEP 700 "versions") is the authority: a file is credited
#     to a release only if its version matches one PyPI lists, and results use PyPI's
#     spelling of that version (for example "0.6c11", not "0.6rc11").
#   - Wheels and modern sdists are parsed with the official "packaging" parsers.
#   - Legacy files (eggs, .exe/.msi installers, .tar.bz2, .tgz, .rpm, .dmg, and
#     platform-tagged builds such as .win32-py2.7 or .linux-x86_64) are handled by a
#     fallback that strips the extension, Python tag and platform tag, then tries each
#     "-" split point, longest version first.
#   - Handles every PEP 440 form (pre, post, dev, epochs) and non-PEP 440 versions
#     such as pytz "2004d" or paramiko "0.1-bulbasaur".
#   - A release's date is the earliest upload time of any of its files.
#   - HTTP requests use a 30-second timeout and retry up to 5 times with backoff on
#     connection errors and 429/5xx responses; a failed project is reported on stderr
#     and the remaining projects still run.
#   - Output: for each project, the number of releases that have files, then a table
#     of the N most recently uploaded releases (default 3) with times in UTC.
#
# Known limitations:
#   - "Most recent" means most recently uploaded, so a backported fix (e.g. 1.26.x
#     after 2.0) can appear above newer versions.
#   - Releases with no files on PyPI are not listed or counted.
#   - Yanked files are included.
#   - Versions that are equal under PEP 440 but listed separately by PyPI
#     (e.g. mercurial "4.3-rc" and "4.3rc0") are merged into one release.
#   - A few old files are skipped (about 0.1% in testing), mainly files uploaded under
#     a release whose version differs from the one in the filename
#     (e.g. numpy-1.10.0.post2.tar.gz in release 1.10.0) and unusual tags such as
#     "winxp32" or cx_Oracle's "-11g".
#   - A dash-style post-release sdist such as celery-3.1.26-1.tar.gz can be credited
#     to the wrong release (here 1.0.0), because the sdist parser splits at the last "-".

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime

import requests
from packaging.utils import (
    InvalidSdistFilename,
    InvalidWheelFilename,
    canonicalize_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import InvalidVersion, Version
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ACCEPT = "application/vnd.pypi.simple.v1+json"

# Every archive suffix seen on PyPI, including legacy ones.
_EXT = re.compile(
    r"\.(tar\.gz|tgz|tar\.bz2|tbz|tar\.xz|tar\.Z|tar|zip|egg|exe|msi|rpm|dmg|whl)$",
    re.I,
)


def _key(v: str) -> Version | str:
    """Comparison key: a Version, or a loose string for non-PEP 440 versions."""
    try:
        return Version(v)
    except InvalidVersion:
        return re.sub(r"[-_.]+", ".", v).lower()


def _version_from_filename(filename: str, known: dict[Version | str, str]) -> str | None:
    # 1. Use the official parsers when the filename follows the spec.
    try:
        if filename.endswith(".whl"):
            v = parse_wheel_filename(filename)[1]
        elif filename.endswith((".tar.gz", ".zip")):
            v = parse_sdist_filename(filename)[1]
        else:
            v = None

        if v is not None and v in known:
            return known[v]  # map back to PyPI's own spelling of the version
    except (InvalidWheelFilename, InvalidSdistFilename, InvalidVersion):
        pass

    # 2. Legacy fallback: try each "-" split point, longest version first, and keep the
    #    first tail that matches a version PyPI lists for this project.
    stem = _EXT.sub("", filename) # get the part of the filename without the extension
    stem = re.sub(r"-py\d(\.\d+)?(-.*)?$", "", stem)  # strip "-py2.7..." tags first,
    stem = re.sub(r"\.(win32|win-amd64|linux-\w+|macosx-[\w.-]+)$", "", stem)  # then platform

    parts = stem.split("-")
    for i in range(1, len(parts)):
        tail = "-".join(parts[i:])
        tail_key = _key(tail)
        if tail_key in known:
            return known[tail_key]

    return None


def make_session() -> requests.Session:
    session = requests.Session()

    retry = Retry(
        total=5,
        connect=5,
        read=5,
        status=5,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )

    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)

    return session


def release_dates(project: str, session: requests.Session | None = None) -> dict[str, datetime]:
    s = session or make_session()
    url = f"https://pypi.org/simple/{canonicalize_name(project)}/"

    r = s.get(url, headers={"Accept": ACCEPT}, timeout=30)
    r.raise_for_status()

    data = r.json()
    known = {_key(v): v for v in data["versions"]}  # PEP 700: authoritative version list

    dates: dict[str, datetime] = {}

    for f in data["files"]:
        v = _version_from_filename(f["filename"], known)
        if v is None:
            continue

        upload_time = f.get("upload-time")
        if not upload_time:  # optional field outside PyPI
            continue
        t = datetime.fromisoformat(upload_time.replace("Z", "+00:00"))

        # A release's date = its earliest file upload.
        if v not in dates or t < dates[v]:
            dates[v] = t

    return dates


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Show PyPI release versions and their first upload dates."
    )
    parser.add_argument("projects", nargs="+", help="PyPI project names, for example: numpy torch")
    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Number of most recent releases to show per project.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    session = make_session()

    for name in args.projects:
        try:
            d = release_dates(name, session=session)
        except requests.RequestException as e:
            print(f"{name}: failed to fetch release data: {e}", file=sys.stderr)
            continue

        print(f"\n{name}: {len(d)} releases with files")
        print(f"  {'Release':15} {'Upload date and time'}")
        print(f"  {'-' * 15} {'-' * 23}")

        for v, t in sorted(d.items(), key=lambda kv: kv[1], reverse=True)[:args.limit]:
            print(f"  {v:15} {t:%Y-%m-%d %H:%M:%S %Z}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())