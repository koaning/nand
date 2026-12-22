"""Run the book as a course with accounts, for your own group of readers.

    python3 scripts/launch_course.py                  # the published book, on port 8000
    python3 scripts/launch_course.py --build          # the book in this folder instead (needs uv)
    python3 scripts/launch_course.py admin you@example.com a-long-password

The course is the public book plus accounts, and nothing else: the same single-page app,
with one extra script on index.html (course/account.js) so readers can sign in and their
progress is stored per reader without reloading the page. Nothing but Python 3 is needed to
run it. The steps:

1. Download PocketBase (https://pocketbase.io) into course/bin/, once, checked against a known
   hash. It is a single program that is the web server, the sign-in and the database at once.
2. Fetch the published book into course/pb_public/. Only files that changed since last time
   are downloaded, so starting again is also how the course catches up with the public book.
   --build uses the notebooks in book/ here, for changes that are not published yet;
   --offline serves what was fetched last time.
3. Add the accounts script to index.html and start PocketBase. It creates the `progress` table
   from course/pb_migrations/ on first start and keeps everything in course/pb_data/. Back up
   that folder; it is the whole course.

The last command above makes you an admin of the dashboard at /_/, where the readers and
their progress are listed.
"""

import argparse
import hashlib
import json
import io
import os
import platform
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import build_book  # next to this file; it knows how to add accounts to a built book

ROOT = Path(__file__).resolve().parent.parent
COURSE = ROOT / "course"
BINARY = COURSE / "bin" / "pocketbase"
SITE = COURSE / "pb_public"
BOOK = "https://koaning.github.io/nand/"  # where the public book is published

VERSION = "0.40.6"
SHA256 = {  # from the release's checksums.txt
    "linux_amd64": "0e1f609158ed945f809f8a02ae012aa0427129c66ebb63c1aee76f2c0309373f",
    "linux_arm64": "d22c66ceb67ca92b7d767f36d826e848a276bcfa3c197ead20bf87c42208984f",
    "darwin_amd64": "970464cfdb8faf0ad57e0b6b806fd85e81f99cb78000a1c9f78cdcb1b36d4b7a",
    "darwin_arm64": "7f2f7544e9ee5994ab69f84b22a4ab9a3bcfed58c1dad7206d05ebeb753f968b",
}


def pocketbase():
    """The path of the PocketBase program, downloading it first if it is not there."""
    marker = BINARY.with_name("version")
    if BINARY.exists() and marker.exists() and marker.read_text() == VERSION:
        return BINARY
    machine = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
    target = f"{platform.system().lower()}_{machine}"
    if target not in SHA256:
        sys.exit(f"No PocketBase download known for this machine ({platform.system()} {platform.machine()}). "
                 f"Put the program at {BINARY} yourself: https://pocketbase.io/docs/")
    url = f"https://github.com/pocketbase/pocketbase/releases/download/v{VERSION}/pocketbase_{VERSION}_{target}.zip"
    print(f"Downloading PocketBase {VERSION} ...")
    with urllib.request.urlopen(url) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != SHA256[target]:
        sys.exit(f"The download from {url} is not the file we expected (its hash differs). Nothing was installed.")
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    BINARY.write_bytes(zipfile.ZipFile(io.BytesIO(archive)).read("pocketbase"))
    BINARY.chmod(0o755)
    marker.write_text(VERSION)
    return BINARY


def get(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def fetch(book):
    """Make SITE a copy of the published book at `book`, downloading only what changed."""
    book = book.rstrip("/") + "/"
    try:
        files = json.loads(get(book + build_book.MANIFEST))
    except Exception as error:
        sys.exit(f"Could not read {book}{build_book.MANIFEST} ({error}).\n"
                 "Use --build to build the book from this folder, or --offline to serve the last copy.")
    for path in files:  # the list comes from the network: it may only name files inside the site
        parts = PurePosixPath(path).parts
        if not parts or PurePosixPath(path).is_absolute() or ".." in parts or "\\" in path:
            sys.exit(f"Refusing a strange file name in the book's file list: {path!r}")

    def stale(path):
        target = SITE / path
        # index.html gets the accounts script added below, so it always starts from a fresh copy
        return path == "index.html" or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != files[path]

    def download(path):
        data = get(book + path)
        if hashlib.sha256(data).hexdigest() != files[path]:
            raise RuntimeError(f"{path} changed while downloading (the book was just republished?): start again")
        target = SITE / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    todo = [path for path in files if stale(path)]
    print(f"Fetching the book from {book}: {len(todo)} of {len(files)} files to download ...")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(download, todo))
    for old in [f for f in SITE.rglob("*") if f.is_file() and f.relative_to(SITE).as_posix() not in files]:
        old.unlink()  # files the book no longer has


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0", help="0.0.0.0 (the default) accepts visitors from outside this machine")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--build", action="store_true", help="build the book from this folder instead of fetching the published one (needs uv)")
    source.add_argument("--offline", action="store_true", help="serve the copy from last time, without fetching or building")
    parser.add_argument("--book", default=BOOK, help=f"where the published book is (default {BOOK}); for a fork of the book")
    sub = parser.add_subparsers(dest="command")
    admin = sub.add_parser("admin", help="create an admin for the dashboard at /_/, or change their password")
    admin.add_argument("email")
    admin.add_argument("password")
    args, build_args = parser.parse_known_args()  # with --build, anything else goes to build_book.py, e.g. --wheel
    if build_args and not args.build:
        parser.error(f"unknown option {build_args[0]}")

    program = pocketbase()
    where = ["--dir", COURSE / "pb_data", "--migrationsDir", COURSE / "pb_migrations"]
    if args.command == "admin":
        return subprocess.call([program, "superuser", "upsert", args.email, args.password, *where])

    if args.offline:
        if not (SITE / "account.js").exists():
            sys.exit("There is no copy of the book here yet: run once without --offline.")
    else:
        if args.build:
            subprocess.run(["uv", "run", "python", ROOT / "scripts" / "build_book.py", SITE, *build_args], cwd=ROOT, check=True)
        else:
            fetch(args.book)
        build_book.add_accounts(SITE)

    print(f"\nThe course is at http://localhost:{args.port}/ and the admin dashboard at http://localhost:{args.port}/_/\n", flush=True)
    os.execv(program, [str(a) for a in [
        program, "serve", "--http", f"{args.host}:{args.port}", *where, "--publicDir", SITE,
        "--indexFallback=false",  # a missing file is a 404, not the contents page
    ]])


if __name__ == "__main__":
    sys.exit(main())
