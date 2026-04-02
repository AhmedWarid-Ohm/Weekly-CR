"""Read git commits and changed files from a watched repository."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


@dataclass
class GitCommit:
    hash: str
    timestamp: str
    message: str
    changed_files: list[str] = field(default_factory=list)

    def short_hash(self) -> str:
        return self.hash[:8]

    def files_summary(self, max_files: int = 3) -> str:
        """Return a short readable list of changed files."""
        if not self.changed_files:
            return ""
        names = [Path(f).name for f in self.changed_files[:max_files]]
        extra = len(self.changed_files) - max_files
        if extra > 0:
            names.append(f"+{extra} autres")
        return ", ".join(names)


def read_commits_for_date(
    repo_path: str | Path,
    target_date: date,
    author: str | None = None,
) -> list[GitCommit]:
    """Return all commits made on target_date in the given repo."""
    path = Path(repo_path)
    if not path.exists():
        raise FileNotFoundError(f"Repo introuvable : {repo_path}")

    since = f"{target_date.isoformat()} 00:00:00"
    until = f"{target_date.isoformat()} 23:59:59"

    cmd = [
        "git", "-C", str(path),
        "log",
        f"--since={since}",
        f"--until={until}",
        "--format=%H\x1f%ai\x1f%s",
        "--no-merges",
    ]
    if author:
        cmd += [f"--author={author}"]

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"git log a échoué : {result.stderr.strip()}")

    commits: list[GitCommit] = []
    for line in result.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f", 2)
        if len(parts) < 3:
            continue
        commit_hash, timestamp, message = parts
        changed_files = _get_changed_files(path, commit_hash)
        commits.append(
            GitCommit(
                hash=commit_hash,
                timestamp=timestamp,
                message=message.strip(),
                changed_files=changed_files,
            )
        )

    return commits


def read_commits_for_week(
    repo_path: str | Path,
    start: date,
    end: date,
    author: str | None = None,
) -> dict[str, list[GitCommit]]:
    """Return commits grouped by ISO date string for the given week range."""
    path = Path(repo_path)
    if not path.exists():
        raise FileNotFoundError(f"Repo introuvable : {repo_path}")

    since = f"{start.isoformat()} 00:00:00"
    until = f"{end.isoformat()} 23:59:59"

    cmd = [
        "git", "-C", str(path),
        "log",
        f"--since={since}",
        f"--until={until}",
        "--format=%H\x1f%ai\x1f%s",
        "--no-merges",
    ]
    if author:
        cmd += [f"--author={author}"]

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"git log a échoué : {result.stderr.strip()}")

    grouped: dict[str, list[GitCommit]] = {}
    for line in result.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f", 2)
        if len(parts) < 3:
            continue
        commit_hash, timestamp, message = parts
        commit_date = timestamp[:10]
        changed_files = _get_changed_files(path, commit_hash)
        commit = GitCommit(
            hash=commit_hash,
            timestamp=timestamp,
            message=message.strip(),
            changed_files=changed_files,
        )
        grouped.setdefault(commit_date, []).append(commit)

    return grouped


def read_uncommitted_changes(repo_path: str | Path) -> list[str]:
    """Return list of files that are modified but not yet committed (staged + unstaged)."""
    path = Path(repo_path)
    if not path.exists():
        raise FileNotFoundError(f"Repo introuvable : {repo_path}")

    # --porcelain gives a stable short format: "XY filename"
    cmd = ["git", "-C", str(path), "status", "--porcelain"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        return []

    files: list[str] = []
    for line in result.stdout.splitlines():
        if len(line) < 4:
            continue
        filename = line[3:].strip()
        if filename:
            files.append(filename)

    return files


def _get_changed_files(repo_path: Path, commit_hash: str) -> list[str]:
    cmd = [
        "git", "-C", str(repo_path),
        "diff-tree", "--no-commit-id", "-r", "--name-only", commit_hash,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        return []
    return [f for f in result.stdout.strip().splitlines() if f]
