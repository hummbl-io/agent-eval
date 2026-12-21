"""Screen the Git index for local evaluation files and common credential markers."""

import os
import subprocess
import sys

LOCAL_DIRS = {b".agent-eval", b"runs", b"traces", b"transcripts"}
LOCAL_SUFFIXES = (
    b".jsonl",
    b".ndjson",
    b".log",
    b".har",
    b".trace.json",
    b".pem",
    b".key",
    b".p12",
    b".pfx",
)
CREDENTIALS = (
    r"-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY( BLOCK)?-----"
    r"|(^|[^[:alnum:]_])(gh[pousr]_[[:alnum:]]{36,}|github_pat_[[:alnum:]_]{40,}"
    r"|sk-[[:alnum:]_-]{32,}|AKIA[0-9A-Z]{16})"
)


def local_path(path: bytes) -> bool:
    parts = path.lower().split(b"/")
    # Only patterns ending in "/" are directory-only in .gitignore.
    return not LOCAL_DIRS.isdisjoint(parts[:-1]) or any(
        part in {b".env", b"credentials.json"}
        or part.startswith(b".env.")
        or part.endswith(LOCAL_SUFFIXES)
        for part in parts
    )


def git(*args: str) -> subprocess.CompletedProcess[bytes]:
    # Use staged objects only. Do not fetch missing blobs or relay Git diagnostics.
    return subprocess.run(
        [
            "git",
            "--no-lazy-fetch",
            "--no-replace-objects",
            # Expansion is expected. Keep every other diagnostic fail-closed.
            "-c",
            "advice.sparseIndexExpanded=false",
            *args,
            "--",
            ":/",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        env={**os.environ, "LC_ALL": "C"},
    )


def main() -> int:
    try:
        index = git("ls-files", "--stage", "--full-name", "-z")
        if index.returncode or index.stderr or not index.stdout:
            raise ValueError
        local = 0
        for record in index.stdout.rstrip(b"\0").split(b"\0"):
            metadata, path = record.split(b"\t", 1)
            mode, _, stage = metadata.split()
            # Do not silently skip conflicts, symlinks or submodules.
            if stage != b"0" or mode not in (b"100644", b"100755"):
                print(
                    "Cannot check unresolved entries, symlinks or submodules.",
                    file=sys.stderr,
                )
                return 2
            if local_path(path):
                local += 1

        matches = git(
            "grep",
            "--cached",
            "--no-textconv",
            "--no-recurse-submodules",
            "-a",
            "-l",
            "-z",
            "-E",
            "-e",
            CREDENTIALS,
        )
        if matches.returncode not in (0, 1) or matches.stderr:
            raise ValueError
    except (OSError, ValueError):
        print(
            "Cannot inspect the index. Check Git support, staged files and local objects.",
            file=sys.stderr,
        )
        return 2

    if local:
        print(f"Found {local} local-only path(s) in the index.", file=sys.stderr)
    if matches.returncode == 0:
        count = matches.stdout.count(b"\0")
        print(f"Found possible credentials in {count} file(s).", file=sys.stderr)
    return int(local > 0 or matches.returncode == 0)


if __name__ == "__main__":
    sys.exit(main())
