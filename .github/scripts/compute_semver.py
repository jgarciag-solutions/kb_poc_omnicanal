#!/usr/bin/env python3
"""Compute SemVer 2.0.0 version names and Git tags from Conventional Commits.

Reads the latest `<project>/vX.Y.Z` tag in Git, inspects non-merge commits since
that tag (scoped to `--app-dir` when commits exist there, otherwise all commits
in range), and computes the next semantic version:

- `MAJOR`: `<type>!: ...`, `<type>(scope)!: ...`, or `BREAKING CHANGE:` / `BREAKING-CHANGE:` in body
- `MINOR`: `feat:` or `feat(scope):`
- `PATCH`: `fix:`, `perf:`, `refactor:`, `chore:`, `docs:`, or any other change

Environment version naming:
- `dev`:   `vX.Y.Z-dev.<sha7>`
- `qa`:    `vX.Y.Z-qa.<sha7>`
- `stage`: `vX.Y.Z-rc.<sha7>`
- `prod`:  `vX.Y.Z` (creates Git tag `<project>/vX.Y.Z`)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAJOR_HEADER_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\([^)]+\))?!:")
BREAKING_BODY_RE = re.compile(r"^BREAKING[ -]CHANGE:\s*", re.MULTILINE)
MINOR_HEADER_RE = re.compile(r"^feat(?:\([^)]+\))?:")


def run_git(args: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def find_latest_tag(project: str, cwd: Path | None = None) -> tuple[str | None, tuple[int, int, int]]:
    tag_re = re.compile(rf"^{re.escape(project)}/v(\d+)\.(\d+)\.(\d+)$")
    raw_tags = run_git(["tag", "--list", f"{project}/v*"], cwd=cwd)
    best_tag: str | None = None
    best_ver: tuple[int, int, int] = (0, 0, 0)

    for line in raw_tags.splitlines():
        tag = line.strip()
        match = tag_re.match(tag)
        if not match:
            continue
        ver = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if best_tag is None or ver > best_ver:
            best_tag = tag
            best_ver = ver

    return best_tag, best_ver


def collect_commits(rev_range: str, app_dir: str | None, cwd: Path | None = None) -> list[tuple[str, str]]:
    base_cmd = ["log", rev_range, "--no-merges", "--format=%s%n%b%x1e"]
    raw = ""

    if app_dir:
        candidate = (cwd or Path.cwd()) / app_dir
        if candidate.exists():
            raw = run_git([*base_cmd, "--", app_dir], cwd=cwd)

    if not raw.strip():
        raw = run_git(base_cmd, cwd=cwd)

    commits: list[tuple[str, str]] = []
    for record in raw.split("\x1e"):
        cleaned = record.strip()
        if not cleaned:
            continue
        lines = cleaned.splitlines()
        subject = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        commits.append((subject, body))
    return commits


def determine_bump(commits: list[tuple[str, str]]) -> str:
    bump = "patch"
    for subject, body in commits:
        if MAJOR_HEADER_RE.match(subject) or BREAKING_BODY_RE.search(body):
            return "major"
        if MINOR_HEADER_RE.match(subject):
            bump = "minor"
    return bump


def apply_bump(version: tuple[int, int, int], bump: str) -> tuple[int, int, int]:
    major, minor, patch = version
    if bump == "major":
        return (major + 1, 0, 0)
    if bump == "minor":
        return (major, minor + 1, 0)
    if bump == "patch":
        return (major, minor, patch + 1)
    return version


def format_version_name(base_version: str, env: str, short_sha: str) -> str:
    env_lower = env.lower()
    if env_lower == "prod":
        return f"v{base_version}"
    if env_lower == "stage":
        return f"v{base_version}-rc.{short_sha}"
    return f"v{base_version}-{env_lower}.{short_sha}"


def compute_version(
    project: str,
    env: str,
    app_dir: str | None = None,
    branch: str | None = None,
    run_id: str | None = None,
    cwd: Path | None = None,
) -> dict[str, str]:
    head_sha = run_git(["rev-parse", "HEAD"], cwd=cwd)
    short_sha = run_git(["rev-parse", "--short=7", "HEAD"], cwd=cwd)
    prev_tag, prev_ver = find_latest_tag(project, cwd=cwd)

    same_commit = False
    if prev_tag is not None:
        tag_sha = run_git(["rev-parse", f"{prev_tag}^{{commit}}"], cwd=cwd)
        if head_sha == tag_sha:
            same_commit = True

    if same_commit:
        bump = "none"
        next_ver = prev_ver
        commit_count = 0
    else:
        rev_range = f"{prev_tag}..HEAD" if prev_tag else "HEAD"
        commits = collect_commits(rev_range, app_dir=app_dir, cwd=cwd)
        commit_count = len(commits)
        bump = determine_bump(commits)
        next_ver = apply_bump(prev_ver, bump)

    base_version = f"{next_ver[0]}.{next_ver[1]}.{next_ver[2]}"
    version_name = format_version_name(base_version, env, short_sha)
    git_tag = f"{project}/v{base_version}"
    should_tag = "true" if (env.lower() == "prod" and not same_commit) else "false"

    desc_parts = [f"env={env}", f"version={version_name}", f"commit={short_sha}"]
    if branch:
        desc_parts.append(f"branch={branch}")
    if run_id:
        desc_parts.append(f"run={run_id}")
    version_description = " | ".join(desc_parts)

    return {
        "previous_tag": prev_tag or "",
        "bump": bump,
        "commits_analyzed": str(commit_count),
        "base_version": base_version,
        "version_name": version_name,
        "version_description": version_description,
        "git_tag": git_tag,
        "should_tag": should_tag,
        "commit_sha": short_sha,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute SemVer version from Conventional Commits.")
    parser.add_argument("--project", required=True, help="Project namespace (e.g. calima, base)")
    parser.add_argument("--env", required=True, help="Target environment (dev, qa, stage, prod)")
    parser.add_argument("--app-dir", default=None, help="Optional project directory to scope commit analysis")
    parser.add_argument("--branch", default=os.environ.get("GITHUB_REF_NAME", ""), help="Git branch name")
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""), help="CI workflow run ID")
    parser.add_argument("--github-output", default=None, help="Path to GITHUB_OUTPUT file")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print JSON output to stdout")
    args = parser.parse_args()

    result = compute_version(
        project=args.project,
        env=args.env,
        app_dir=args.app_dir,
        branch=args.branch or None,
        run_id=args.run_id or None,
    )

    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as fh:
            for key, value in result.items():
                fh.write(f"{key}={value}\n")

    if args.as_json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"Computed version: {result['version_name']} "
            f"(bump={result['bump']}, prev={result['previous_tag'] or 'none'}, "
            f"commits={result['commits_analyzed']}, tag={result['git_tag']} [create={result['should_tag']}])"
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
