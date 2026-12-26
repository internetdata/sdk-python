#!/usr/bin/env python3

"""Runs the integration suite against the package as PUBLISHED on PyPI, which is the one
thing the unit suite cannot check: that suite tests this working tree, so it stays green
through a tag that was never pushed, an sdist that ships no `src`, or a wheel a consumer
cannot import.

    python3 scripts/run.py         # from integration/, with any python3 on PATH
    ./scripts/run.sh               # the same thing in docker

Two conditions make the run meaningless rather than failing, and each one skips with a
reason instead:

  1. Nothing on PyPI satisfies the constraint in requirements.txt. Before the first
     release there is no artifact to test, and that is what CI observes until then. An
     index that cannot be asked fails the run instead.
  2. The staging key is missing. The suite still collects, and every test that needs the
     key skips from inside it, so the reason lands in the pytest output rather than only
     here. A test that carries no key runs regardless.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import venv
from pathlib import Path

INTEGRATION = Path(__file__).resolve().parent.parent
PACKAGE = "internetdata"
PYPI = "https://pypi.org/simple"

# Imported before anything is installed, so it must not touch the package under test.
sys.path.insert(0, str(INTEGRATION))
import credential


def main() -> int:
    constraint = requirement()
    python = build_venv()

    resolved = resolve(python, constraint)
    if resolved is None:
        skip(f"nothing on PyPI satisfies {constraint}, so there is no published artifact to test")
        return 0
    version, url = resolved
    print(f"==> {constraint} matches published {version} at {url}")

    reason = credential.skip_reason()
    if reason:
        credential.notice(f"{reason}: the tests that need it will collect and skip")
    else:
        print(f"==> running against {credential.STAGING}")

    run([str(python), "-m", "pip", "install", "--quiet", "-r", "requirements.txt"])
    # The gate that proves the suite is testing the release rather than the tree beside it
    # lives in conftest.py, where the import has actually happened.
    return subprocess.run([str(python), "-m", "pytest"], cwd=INTEGRATION, check=False).returncode


def requirement() -> str:
    """The package constraint, read from requirements.txt so there is one copy of it."""
    for line in (INTEGRATION / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line.startswith(PACKAGE):
            return line
    raise SystemExit(f"requirements.txt names no {PACKAGE} constraint")


def build_venv() -> Path:
    """A virtualenv of its own, rebuilt every run.

    Cleared rather than reused so a daily run always resolves the constraint afresh: a venv
    carrying yesterday's install would go on testing whatever the first run happened to
    pick and stop noticing new releases.
    """
    root = INTEGRATION / ".venv"
    shutil.rmtree(root, ignore_errors=True)
    venv.EnvBuilder(with_pip=True, clear=True).create(root)
    python = root / "bin" / "python"
    run([str(python), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    return python


def resolve(python: Path, constraint: str) -> tuple[str, str] | None:
    """The version pip WOULD install, and where from, or None when nothing satisfies it.

    This is pip's own resolver rather than a query against the JSON API, so the answer is
    exactly what an install would see, yanked releases and requires-python included. pip
    reports an index it could not reach as one holding nothing, so the index is asked
    first, and only its own word that it has no file of the package skips the run.
    """
    if not listed(index_url(python)):
        return None
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.json"
        result = subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--dry-run",
                "--no-deps",
                "--quiet",
                "--report",
                str(report),
                constraint,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            stderr = result.stderr.lower()
            # "from versions: none" is pip losing the index that just listed the package, unless
            # it says this Python is too old for what is there.
            lost = "from versions: none" in stderr and "different python version" not in stderr
            if "no matching distribution" in stderr and not lost:
                return None
            raise SystemExit(f"pip could not resolve {constraint}:\n{result.stderr}")
        install = json.loads(report.read_text())["install"]

    version = install[0]["metadata"]["version"]
    url = install[0]["download_info"]["url"]
    # A `file://` here is a local build being passed off as a release, which every test
    # downstream would then pass against.
    if not url.startswith("https://"):
        raise SystemExit(f"{PACKAGE} resolved to {url}, which is not a registry")
    return version, url


def index_url(python: Path) -> str:
    """The index pip installs from: PIP_INDEX_URL, else its configuration, else PyPI."""
    # `pip config get` misses keys that `pip config list` prints.
    command = [str(python), "-m", "pip", "config", "list"]
    listing = subprocess.run(command, capture_output=True, text=True, check=False).stdout
    settings = dict(line.split("=", 1) for line in listing.splitlines() if "=" in line)
    configured = (settings.get(key) for key in ("install.index-url", "global.index-url"))
    found = os.environ.get("PIP_INDEX_URL") or next(filter(None, configured), "")
    return found.strip().strip("'\"") or PYPI


def listed(index: str) -> bool:
    """Whether the index has a file of the package. False only on its own word, a 404 or an
    empty list: an index that cannot be asked ends the run, never skips it."""
    headers = {"Accept": "application/vnd.pypi.simple.v1+json, text/html;q=0.1"}
    # A login in the address, which pip takes, goes in a header and never into a message.
    parts = urllib.parse.urlsplit(index)
    login, _, host = parts.netloc.rpartition("@")
    if login:
        encoded = base64.b64encode(urllib.parse.unquote(login).encode()).decode()
        headers["Authorization"] = f"Basic {encoded}"
    url = f"{parts._replace(netloc=host).geturl().rstrip('/')}/{PACKAGE}/"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=60) as res:
            body = res.read()
            kind = res.headers.get_content_type()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise SystemExit(f"the index answered {error.code} for {url}") from error
    except OSError as error:
        raise SystemExit(f"could not reach the index at {url}: {error}") from error
    # A page in HTML is left for pip to read.
    return not kind.endswith("json") or bool(json.loads(body)["files"])


def run(command: list[str]) -> None:
    print(f"==> {' '.join(Path(part).name if '/' in part else part for part in command)}")
    subprocess.run(command, cwd=INTEGRATION, check=True)


def skip(reason: str) -> None:
    print(f"==> SKIPPED: {reason}")
    credential.notice(f"Integration suite skipped: {reason}")


if __name__ == "__main__":
    sys.exit(main())
