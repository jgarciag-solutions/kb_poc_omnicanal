#!/usr/bin/env python3
"""Provision a self-contained Git worktree for agile agentic CXAS development.

Creates a new Git worktree with real local copies (never escaping symlinks) of:
- Isolated Python virtual environment (`.venv/`) with `cxas-scrapi` and test tools
- Hidden & IDE/agent configuration files/directories (`.active-project`,
  `.agents/`, `.gemini/`, `.claude/`, `.github/`, `.vscode/`, `.env`)
- Project CXAS local configs (`<app_dir>/environment.json`, `<app_dir>/eval-reports/`,
  and isolated `<app_dir>/gecx-config.json` optionally paired with `cxas branch`)
- Concrete ATDD task instruction file (`.worktree-instructions.md`, gitignored at worktree root, or custom path)

Runs a post-provisioning self-containment audit confirming zero escaping symlinks
(relative links that stay inside the worktree, such as `.claude/skills/*`, are allowed),
a working local `.venv`, and zero tracked secret files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Pattern to extract a CXAS app UUID from `cxas branch` CLI output.
APP_RESOURCE_RE = re.compile(
    r"projects/[^/\s]+/locations/[^/\s]+/apps/([0-9a-fA-F-]{8,})"
)
APP_ID_LINE_RE = re.compile(
    r"(?:app[_\s-]*id|deployed_app_id)\s*[:=]\s*([0-9a-fA-F-]{8,})",
    re.IGNORECASE,
)

# Secret or local-only filenames that must never appear as tracked files in git.
FORBIDDEN_TRACKED_RE = re.compile(
    r"(^|/)(gecx-config\.json|environment(\.[^.]+)?\.json|\.env(\..*)?|\.active-project|\.worktree-instructions\.md|\.venv(/|$))"
)

# Built-in fallback project -> app_dir mapping when project-branches.yml is absent.
DEFAULT_PROJECT_DIRS = {
    "calima": "cxas-roadshow-calima",
    "base": "proyecto_configurador",
}


def _run(
    cmd: list[str],
    cwd: Path | None = None,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute a subprocess command and return its completed process object."""
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        capture_output=True,
        text=True,
        check=check,
    )


def _git_toplevel(cwd: Path | None = None) -> Path:
    """Resolve the absolute top-level directory of the current Git workspace."""
    proc = _run(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
    return Path(proc.stdout.strip()).resolve()


def _parse_branch_metadata(branch: str) -> tuple[str, str, str]:
    """Extract `(project, category, slug)` from a repository branch name.

    Supports `<project>/features/<slug>`, `<project>/fixes/<slug>`,
    `core/features/<slug>`, and falls back cleanly for custom branch names.
    """
    parts = [p for p in branch.strip().split("/") if p]
    if len(parts) >= 3 and parts[1] in {"features", "fixes", "env"}:
        project = parts[0]
        category = parts[1]
        slug = "-".join(parts[2:])
        return project, category, slug
    if len(parts) == 2:
        return parts[0], "features", parts[1]
    return "core", "features", re.sub(r"[^a-zA-Z0-9._-]+", "-", branch).strip("-")


def _resolve_project_app_dir(
    source_root: Path, project: str, explicit_app_dir: str | None
) -> str:
    """Resolve the project application directory from CLI flag or project map."""
    if explicit_app_dir:
        return explicit_app_dir.strip("/")
    if project == "core":
        return ""

    # Try parsing `.github/project-branches.yml` without requiring PyYAML.
    mapping_file = source_root / ".github" / "project-branches.yml"
    if mapping_file.is_file():
        text = mapping_file.read_text(encoding="utf-8")
        # Match the indented block for `<project>:` and capture its `directory:`.
        pattern = re.compile(
            rf"^\s{{2}}{re.escape(project)}:\s*$.*?^\s{{4}}directory:\s*[\"']?([^\"'\n]+)[\"']?",
            re.MULTILINE | re.DOTALL,
        )
        match = pattern.search(text)
        if match:
            directory = match.group(1).strip().strip("/")
            if directory and directory != ".":
                return directory

    # Fallback to built-in mapping or direct folder named after project.
    if project in DEFAULT_PROJECT_DIRS:
        return DEFAULT_PROJECT_DIRS[project]
    if (source_root / project).is_dir():
        return project
    return ""


def _resolve_target_pr_branch(project: str, category: str) -> str:
    """Infer the expected Pull Request target branch for a worktree branch."""
    if project == "core":
        return "core/main"
    if category == "fixes":
        return f"{project}/env/dev"
    return f"{project}/env/dev"


def _compute_default_worktree_path(
    source_root: Path, project: str, slug: str
) -> Path:
    """Compute the default sibling worktree directory path next to the main repo."""
    # Derive the canonical base repo folder name even when invoked from a sibling worktree.
    common_git_dir = Path(
        _run(["git", "rev-parse", "--git-common-dir"], cwd=source_root).stdout.strip()
    )
    if not common_git_dir.is_absolute():
        common_git_dir = (source_root / common_git_dir).resolve()
    main_repo_root = common_git_dir.parent
    repo_name = main_repo_root.name

    safe_slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", slug).strip("-")
    if project == "core":
        folder_name = f"{repo_name}-{safe_slug}"
    else:
        folder_name = f"{repo_name}-{project}-{safe_slug}"
    return main_repo_root.parent / folder_name


def _discover_config_sources(
    source_root: Path, project: str, explicit_config_source: Path | None
) -> list[Path]:
    """Build an ordered list of candidate workspaces to copy local configs from.

    Prioritizes an explicit `--config-source`, then the invoking workspace, and
    finally any existing sibling worktree checked out on `<project>/main` or
    `<project>/env/dev` so running from `core/main` still finds project configs.
    """
    candidates: list[Path] = []
    if explicit_config_source:
        candidates.append(explicit_config_source.resolve())
    candidates.append(source_root.resolve())

    # Inspect registered git worktrees to locate `<project>/main` or `<project>/env/dev`.
    proc = _run(["git", "worktree", "list", "--porcelain"], cwd=source_root, check=False)
    if proc.returncode == 0:
        current_path: Path | None = None
        preferred_branches = {
            f"refs/heads/{project}/main",
            f"refs/heads/{project}/env/dev",
            f"refs/heads/{project}/env/qa",
        }
        for line in proc.stdout.splitlines():
            if line.startswith("worktree "):
                current_path = Path(line[len("worktree ") :].strip())
            elif line.startswith("branch ") and current_path is not None:
                branch_ref = line[len("branch ") :].strip()
                if branch_ref in preferred_branches and current_path.is_dir():
                    resolved = current_path.resolve()
                    if resolved not in candidates:
                        candidates.append(resolved)

    return candidates


def _copy_real_file(src: Path, dst: Path) -> bool:
    """Copy a regular file (dereferencing any source symlink) as a real file."""
    if not src.exists():
        return False
    real_src = src.resolve()
    if not real_src.is_file():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Remove any pre-existing symlink at destination before copying.
    if dst.is_symlink():
        dst.unlink()
    shutil.copy2(real_src, dst)
    return True


def _copy_real_tree(src: Path, dst: Path) -> bool:
    """Copy a directory tree as real files and folders (never preserving symlinks)."""
    if not src.exists():
        return False
    real_src = src.resolve()
    if not real_src.is_dir():
        return False
    # Remove destination symlink if present so copytree writes a real directory.
    if dst.is_symlink():
        dst.unlink()
    shutil.copytree(real_src, dst, symlinks=False, dirs_exist_ok=True)
    return True


def _find_source_venv(candidates: list[Path]) -> Path | None:
    """Locate an existing `.venv` with a Python binary among candidate workspaces."""
    for root in candidates:
        venv_dir = root / ".venv"
        if venv_dir.exists():
            real_venv = venv_dir.resolve()
            if (real_venv / "bin" / "python").exists():
                return real_venv
    return None


def _discover_declarative_install_args(target_root: Path) -> list[str]:
    """Build `uv pip install` arguments from declarative manifests in `target_root`.

    Mirrors `.agents/skills/cxas-agent-foundry/scripts/setup.sh` for `cxas-scrapi`
    workspaces (editable SDK + CLI/test dependencies) and includes any
    `services/*/requirements.txt` files present in the worktree.
    """
    args: list[str] = []

    scrapi_dir: Path | None = None
    for candidate in (target_root / "pyproject.toml", target_root / "cxas-scrapi" / "pyproject.toml"):
        if candidate.is_file():
            try:
                if "cxas-scrapi" in candidate.read_text(encoding="utf-8", errors="ignore"):
                    scrapi_dir = candidate.parent
                    break
            except OSError:
                continue

    if scrapi_dir is not None:
        args.extend(["-e", str(scrapi_dir), "rich", "InquirerPy", "pytest", "pyyaml"])
    elif (target_root / "pyproject.toml").is_file():
        args.extend(["-e", str(target_root)])
    elif (target_root / "requirements.txt").is_file():
        args.extend(["-r", str(target_root / "requirements.txt")])

    for req_file in sorted(target_root.glob("services/*/requirements.txt")):
        if req_file.is_file():
            args.extend(["-r", str(req_file)])

    return args


def _run_uv_pip_install(
    uv_bin: str,
    target_python: Path,
    install_args: list[str],
    cwd: Path,
    offline: bool,
) -> subprocess.CompletedProcess[str]:
    """Run `uv pip install` against `target_python`, optionally offline from cache."""
    cmd = [uv_bin, "pip", "install", "--python", str(target_python)]
    if offline:
        cmd.append("--offline")
    cmd.append("--quiet")
    cmd.extend(install_args)
    return _run(cmd, cwd=cwd, check=False)


def _provision_real_venv(
    target_root: Path, candidates: list[Path], skip_venv: bool
) -> dict[str, str]:
    """Create a real, isolated `.venv/` inside the new worktree (never a symlink).

    Prefers clean declarative installation from the target worktree's own
    manifests (`pyproject.toml`, `requirements.txt`, `services/*/requirements.txt`)
    using `uv`'s offline cache first, falling back to online resolution and
    only replicating `source_venv` via `pip freeze` / site-packages copy when
    declarative manifests are absent or fail.
    """
    target_venv = target_root / ".venv"
    if skip_venv:
        return {"status": "skipped", "path": str(target_venv)}

    # Guard against accidental pre-existing symlink at target `.venv`.
    if target_venv.is_symlink():
        target_venv.unlink()

    uv_bin = shutil.which("uv")
    source_venv = _find_source_venv(candidates)

    # Detect source Python major.minor version so wheels match cached artifacts.
    py_version: str | None = None
    if source_venv is not None:
        ver_proc = _run(
            [
                str(source_venv / "bin" / "python"),
                "-c",
                "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')",
            ],
            check=False,
        )
        if ver_proc.returncode == 0 and ver_proc.stdout.strip():
            py_version = ver_proc.stdout.strip()

    # Create the real virtual environment inside target_root/.venv.
    if uv_bin:
        venv_cmd = [uv_bin, "venv", str(target_venv), "--clear", "--quiet"]
        if py_version:
            venv_cmd.extend(["--python", py_version])
        _run(venv_cmd, cwd=target_root)
    else:
        _run([sys.executable, "-m", "venv", str(target_venv)], cwd=target_root)

    target_python = target_venv / "bin" / "python"

    # Prefer clean declarative installation from the target worktree's manifests
    # (offline uv cache first, then online resolution).
    install_mode = "empty"
    declarative_args = _discover_declarative_install_args(target_root)
    if declarative_args and uv_bin:
        if _run_uv_pip_install(
            uv_bin, target_python, declarative_args, target_root, offline=True
        ).returncode == 0:
            install_mode = "uv-declarative-offline"
        elif _run_uv_pip_install(
            uv_bin, target_python, declarative_args, target_root, offline=False
        ).returncode == 0:
            install_mode = "uv-declarative-online"

    # Fallback: replicate packages from source `.venv` when no declarative
    # manifests exist or declarative install could not complete.
    if install_mode == "empty" and source_venv is not None and uv_bin:
        freeze_proc = _run(
            [uv_bin, "pip", "freeze", "--python", str(source_venv / "bin" / "python")],
            check=False,
        )
        frozen_lines = [
            line.strip()
            for line in freeze_proc.stdout.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        if frozen_lines:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", encoding="utf-8", delete=False
            ) as req_fh:
                req_fh.write("\n".join(frozen_lines) + "\n")
                req_path = Path(req_fh.name)
            try:
                req_args = ["-r", str(req_path)]
                if _run_uv_pip_install(
                    uv_bin, target_python, req_args, target_root, offline=True
                ).returncode == 0:
                    install_mode = f"uv-offline ({len(frozen_lines)} pkgs)"
                elif _run_uv_pip_install(
                    uv_bin, target_python, req_args, target_root, offline=False
                ).returncode == 0:
                    install_mode = f"uv-online ({len(frozen_lines)} pkgs)"
                else:
                    # Final fallback: copy real site-packages from source venv (no symlinks).
                    install_mode = _copy_site_packages_fallback(
                        source_venv, target_venv
                    )
            finally:
                if req_path.exists():
                    req_path.unlink()

    return {"status": "created", "mode": install_mode, "path": str(target_venv)}


def _copy_site_packages_fallback(source_venv: Path, target_venv: Path) -> str:
    """Fallback for offline/air-gapped hosts: copy site-packages and rewrite bin scripts."""
    src_sites = list(source_venv.glob("lib/python*/site-packages"))
    dst_sites = list(target_venv.glob("lib/python*/site-packages"))
    if not src_sites or not dst_sites:
        return "fallback-skipped"

    # Copy all installed packages as real files inside the new worktree's venv.
    _copy_real_tree(src_sites[0], dst_sites[0])

    # Copy console entry-point scripts and rewrite shebangs to point at the new venv.
    src_bin = source_venv / "bin"
    dst_bin = target_venv / "bin"
    old_prefix = str(source_venv).encode("utf-8")
    new_prefix = str(target_venv).encode("utf-8")
    copied_bins = 0
    for item in src_bin.iterdir():
        dst_item = dst_bin / item.name
        if dst_item.exists() or item.is_symlink() or not item.is_file():
            continue
        raw = item.read_bytes()
        if raw.startswith(b"#!") and old_prefix in raw.splitlines()[0]:
            first_line, *rest = raw.splitlines(keepends=True)
            raw = first_line.replace(old_prefix, new_prefix) + b"".join(rest)
        dst_item.write_bytes(raw)
        dst_item.chmod(item.stat().st_mode)
        copied_bins += 1

    return f"copied-site-packages ({copied_bins} entrypoints)"


def _provision_hidden_and_local_configs(
    target_root: Path, candidates: list[Path], app_dir: str
) -> list[str]:
    """Copy required hidden and gitignored workspace configs as real local files."""
    provisioned: list[str] = []

    # 1. Write `.active-project` as a real file pointing to the project app_dir.
    if app_dir:
        active_file = target_root / ".active-project"
        if active_file.is_symlink():
            active_file.unlink()
        active_file.write_text(f"{app_dir}\n", encoding="utf-8")
        provisioned.append(".active-project")

    # 2. Ensure tracked hidden config files exist (copy from source if base branch lacked them).
    tracked_hidden_files = [
        ".gemini/settings.json",
        ".claude/settings.json",
    ]
    for rel_path in tracked_hidden_files:
        dst = target_root / rel_path
        if not dst.exists():
            for cand in candidates:
                if _copy_real_file(cand / rel_path, dst):
                    provisioned.append(rel_path)
                    break

    # 3. Copy gitignored local hidden files/folders as real copies (never symlinks).
    local_hidden_files = [
        ".env",
        ".claude/settings.local.json",
    ]
    if app_dir:
        local_hidden_files.append(f"{app_dir}/.env")

    for rel_path in local_hidden_files:
        dst = target_root / rel_path
        if dst.exists() and not dst.is_symlink():
            continue
        for cand in candidates:
            if _copy_real_file(cand / rel_path, dst):
                provisioned.append(rel_path)
                break

    local_hidden_dirs = [
        ".gemini/agents",
        ".vscode",
    ]
    for rel_dir in local_hidden_dirs:
        dst = target_root / rel_dir
        if dst.exists() and not dst.is_symlink():
            continue
        for cand in candidates:
            if _copy_real_tree(cand / rel_dir, dst):
                provisioned.append(f"{rel_dir}/")
                break

    # 4. Provision project-level `environment*.json` and `eval-reports/` directory.
    if app_dir:
        target_app_dir = target_root / app_dir
        if target_app_dir.is_dir():
            eval_reports_dir = target_app_dir / "eval-reports"
            eval_reports_dir.mkdir(parents=True, exist_ok=True)
            provisioned.append(f"{app_dir}/eval-reports/")

            copied_env = False
            for cand in candidates:
                cand_app_dir = cand / app_dir
                if not cand_app_dir.is_dir():
                    continue
                for env_file in sorted(cand_app_dir.glob("environment*.json")):
                    dst_env = target_app_dir / env_file.name
                    if _copy_real_file(env_file, dst_env):
                        provisioned.append(f"{app_dir}/{env_file.name}")
                        if env_file.name == "environment.json":
                            copied_env = True
                if copied_env:
                    break

            # Synthesize a valid `environment.json` from `app.json` if none existed anywhere.
            if not copied_env:
                synthesized = _synthesize_environment_json(target_app_dir)
                if synthesized:
                    provisioned.append(f"{app_dir}/environment.json (synthesized)")

    return provisioned


def _synthesize_environment_json(target_app_dir: Path) -> bool:
    """Create a skeleton `environment.json` from `app.json` variableDeclarations."""
    app_json_path: Path | None = None
    for candidate in [
        target_app_dir / "cxas_app" / "app.json",
        target_app_dir / "app.json",
    ]:
        if candidate.is_file():
            app_json_path = candidate
            break
    if app_json_path is None:
        return False

    try:
        app_data = json.loads(app_json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False

    # Collect every variableDeclaration whose default starts with `$`.
    env_decls = []
    for var_decl in app_data.get("variableDeclarations", []):
        default_val = var_decl.get("schema", {}).get("default")
        if isinstance(default_val, str) and default_val.startswith("$"):
            env_decls.append(
                {
                    "name": var_decl.get("name", ""),
                    "schema": {
                        "type": var_decl.get("schema", {}).get("type", "STRING"),
                        "default": "",
                    },
                }
            )
    if not env_decls:
        return False

    env_payload = {"app": {"variableDeclarations": env_decls}}
    dst = target_app_dir / "environment.json"
    dst.write_text(json.dumps(env_payload, indent=2) + "\n", encoding="utf-8")
    return True


def _load_base_gecx_config(
    candidates: list[Path], app_dir: str
) -> dict[str, object]:
    """Load the base `gecx-config.json` from candidate workspaces or example file."""
    for cand in candidates:
        for rel in [f"{app_dir}/gecx-config.json", "gecx-config.json"]:
            cfg_path = cand / rel
            if cfg_path.exists():
                try:
                    return json.loads(cfg_path.resolve().read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue

    # Fall back to repository example config template.
    for cand in candidates:
        example_path = cand / "gecx-config.example.json"
        if example_path.is_file():
            try:
                return json.loads(example_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue

    return {
        "gcp_project_id": "",
        "location": "us",
        "app_name": app_dir or "cxas-agent",
        "deployed_app_id": "",
        "app_dir": "cxas_app/",
        "model": "gemini-composite-v2",
        "modality": "text",
        "default_channel": "text",
    }


def _extract_app_id(output: str) -> str:
    """Extract a CXAS app UUID from `cxas branch` command output."""
    match = APP_RESOURCE_RE.search(output)
    if match:
        return match.group(1)
    match = APP_ID_LINE_RE.search(output)
    if match:
        return match.group(1)
    return ""


def _provision_gecx_config_and_branch_app(
    target_root: Path,
    candidates: list[Path],
    app_dir: str,
    slug: str,
    cxas_source_app: str | None,
    cxas_app_name: str | None,
    cxas_app_id: str | None,
    skip_cxas_branch: bool,
) -> dict[str, str]:
    """Create isolated `<app_dir>/gecx-config.json` and optionally branch a CXAS app.

    Never copies the parent `dev`/`main` `deployed_app_id` into the new worktree,
    preventing accidental pushes to shared environment apps.
    """
    if not app_dir or not (target_root / app_dir).is_dir():
        return {"status": "not-applicable", "app_name": "", "app_id": ""}

    base_cfg = _load_base_gecx_config(candidates, app_dir)
    base_app_name = str(base_cfg.get("app_name") or app_dir)
    safe_slug = re.sub(r"[^a-zA-Z0-9-]+", "-", slug).strip("-").lower()
    feature_app_name = cxas_app_name or f"{base_app_name}-{safe_slug}"

    gcp_project = str(base_cfg.get("gcp_project_id") or "")
    location = str(base_cfg.get("location") or "us")
    source_app_ref = cxas_source_app or str(
        base_cfg.get("deployed_app_id") or base_app_name
    )

    resolved_app_id = cxas_app_id or ""
    branch_status = "manual-pending"

    # Optionally create an isolated CXAS branch app using the new worktree's venv.
    if not skip_cxas_branch and not resolved_app_id and gcp_project and source_app_ref:
        cxas_bin = target_root / ".venv" / "bin" / "cxas"
        cmd = [
            str(cxas_bin) if cxas_bin.exists() else "cxas",
            "--no-input",
            "branch",
            source_app_ref,
            "--new-name",
            feature_app_name,
            "--project-id",
            gcp_project,
            "--location",
            location,
        ]
        proc = _run(cmd, cwd=target_root, check=False)
        combined_out = f"{proc.stdout}\n{proc.stderr}"
        if proc.returncode == 0:
            resolved_app_id = _extract_app_id(combined_out)
            branch_status = "branched"
        else:
            branch_status = f"branch-failed: {combined_out.strip().splitlines()[-1] if combined_out.strip() else 'unknown error'}"
    elif resolved_app_id:
        branch_status = "explicit-id"
    elif skip_cxas_branch:
        branch_status = "skipped"

    # Write isolated gecx-config.json as a real file (never copying source deployed_app_id).
    new_cfg = dict(base_cfg)
    new_cfg["app_name"] = feature_app_name
    new_cfg["deployed_app_id"] = resolved_app_id

    cfg_dst = target_root / app_dir / "gecx-config.json"
    if cfg_dst.is_symlink():
        cfg_dst.unlink()
    cfg_dst.write_text(json.dumps(new_cfg, indent=2) + "\n", encoding="utf-8")

    return {
        "status": branch_status,
        "app_name": feature_app_name,
        "app_id": resolved_app_id,
        "config_path": str(cfg_dst),
    }


def _format_bullets(items: list[str], placeholder: str) -> str:
    """Format a list of strings as indented Markdown bullet items."""
    cleaned = [item.strip() for item in items if item.strip()]
    if not cleaned:
        return f"  - {placeholder}"
    return "\n".join(f"  - `{item}`" if not item.startswith("`") else f"  - {item}" for item in cleaned)


def _provision_instructions_file(
    target_root: Path,
    skill_root: Path,
    project: str,
    app_dir: str,
    branch: str,
    base_branch: str,
    target_pr_branch: str,
    slug: str,
    cxas_app_name: str,
    cxas_app_id: str,
    explicit_path: str | None,
    instructions_from: Path | None,
    title: str | None,
    purpose: str | None,
    owned_files: list[str],
    forbidden_files: list[str],
    prd_refs: str | None,
    tdd_refs: str | None,
) -> Path:
    """Create the worktree task instruction file from a custom file or template."""
    # Default to a single gitignored `.worktree-instructions.md` at worktree root
    # so new worktrees never inherit stale todos from other branches/waves.
    rel_path = explicit_path.lstrip("/") if explicit_path else ".worktree-instructions.md"

    dst = target_root / rel_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        dst.unlink()

    # Copy pre-authored instruction file directly when provided by the supervisor.
    if instructions_from is not None:
        _copy_real_file(instructions_from, dst)
        return dst

    # Otherwise render from the skill's bundled ATDD template.
    template_path = skill_root / "resources" / "worktree-instructions-template.md"
    content = template_path.read_text(encoding="utf-8")

    default_prd = f"`{app_dir}/prd.md` *(indicar REQs/POLs exactos)*" if app_dir else "*(N/A para rama core)*"
    default_tdd = f"`{app_dir}/tdd.md` *(indicar secciones y trazabilidad)*" if app_dir else "*(N/A para rama core)*"

    replacements = {
        "{{TITLE}}": title or f"{project} · {slug}",
        "{{PURPOSE}}": purpose
        or "COMPLETAR POR EL SUPERVISOR: describir objetivo funcional, reglas de negocio y resultado esperado.",
        "{{PROJECT}}": project,
        "{{APP_DIR}}": app_dir or ".",
        "{{BRANCH}}": branch,
        "{{BASE_BRANCH}}": base_branch,
        "{{TARGET_PR_BRANCH}}": target_pr_branch,
        "{{WORKTREE_PATH}}": str(target_root),
        "{{CXAS_APP_NAME}}": cxas_app_name or "*(N/A)*",
        "{{CXAS_APP_ID}}": cxas_app_id or "*(pendiente: ejecutar `uv run cxas branch`)*",
        "{{INSTRUCTIONS_REL_PATH}}": rel_path,
        "{{OWNED_FILES_BULLETS}}": _format_bullets(
            owned_files,
            "COMPLETAR: listar archivos y carpetas exclusivos de este worktree.",
        ),
        "{{FORBIDDEN_FILES_BULLETS}}": _format_bullets(
            forbidden_files,
            "COMPLETAR: listar archivos compartidos o de otros carriles paralelos que NO deben tocarse.",
        ),
        "{{PRD_REFS}}": prd_refs or default_prd,
        "{{TDD_REFS}}": tdd_refs or default_tdd,
    }

    for token, value in replacements.items():
        content = content.replace(token, value)

    dst.write_text(content, encoding="utf-8")
    return dst


def _find_escaping_symlinks(target_root: Path, scan_dir: Path) -> list[str]:
    """Return symlinks under `scan_dir` whose resolved target lies outside `target_root`.

    Relative links that resolve inside the worktree are allowed, because they keep
    working when the worktree is moved or opened in a sandbox. Returned paths are
    relative to `target_root`.
    """
    escaping: list[str] = []
    if not scan_dir.is_dir() or scan_dir.is_symlink():
        return escaping

    real_root = target_root.resolve()
    # `os.walk` does not descend into symlinked directories, so each link is
    # inspected once and linked trees are not scanned twice.
    for current, dir_names, file_names in os.walk(scan_dir):
        for name in dir_names + file_names:
            path = Path(current) / name
            if not path.is_symlink():
                continue
            # A broken link resolves to its would-be target, so it is still classified.
            resolved = path.resolve()
            if resolved != real_root and real_root not in resolved.parents:
                escaping.append(str(path.relative_to(target_root)))
    return sorted(escaping)


def _verify_worktree(
    target_root: Path,
    app_dir: str,
    instructions_path: Path,
    skip_venv: bool,
) -> dict[str, object]:
    """Audit the provisioned worktree for symlinks, working venv, and secret hygiene."""
    symlink_violations: list[str] = []
    checked_paths = [
        target_root / ".venv",
        target_root / ".active-project",
        target_root / ".agents",
        target_root / ".gemini",
        target_root / ".gemini" / "agents",
        target_root / ".claude",
        target_root / ".github",
        target_root / ".vscode",
        target_root / ".env",
        instructions_path,
    ]
    if app_dir:
        checked_paths.extend(
            [
                target_root / app_dir / "gecx-config.json",
                target_root / app_dir / "environment.json",
                target_root / app_dir / "eval-reports",
                target_root / app_dir / ".env",
            ]
        )

    # Confirm zero provisioned paths are symlinks.
    for path in checked_paths:
        if path.is_symlink():
            symlink_violations.append(str(path.relative_to(target_root)))

    # Tracked agent configs may contain relative links that stay inside the worktree
    # (e.g. `.claude/skills/<skill>` -> `../../.agents/skills/<skill>`); only links
    # whose target leaves the worktree break self-containment.
    for rel_dir in (".agents", ".claude"):
        for rel_link in _find_escaping_symlinks(target_root, target_root / rel_dir):
            if rel_link not in symlink_violations:
                symlink_violations.append(rel_link)

    # Verify Python environment imports inside the new worktree.
    venv_ok = True
    venv_note = "skipped"
    if not skip_venv:
        py_bin = target_root / ".venv" / "bin" / "python"
        if not py_bin.exists():
            venv_ok = False
            venv_note = "missing .venv/bin/python"
        else:
            probe = _run(
                [str(py_bin), "-c", "import sys; print(sys.executable)"],
                cwd=target_root,
                check=False,
            )
            venv_ok = probe.returncode == 0
            venv_note = probe.stdout.strip() if venv_ok else probe.stderr.strip()

    # Verify zero forbidden local/secret files are tracked or staged in git.
    git_ls = _run(["git", "ls-files"], cwd=target_root, check=False)
    tracked_secrets = [
        line
        for line in git_ls.stdout.splitlines()
        if FORBIDDEN_TRACKED_RE.search(line)
    ]

    ok = (not symlink_violations) and venv_ok and (not tracked_secrets)
    return {
        "ok": ok,
        "symlink_violations": symlink_violations,
        "venv_ok": venv_ok,
        "venv_note": venv_note,
        "tracked_secrets": tracked_secrets,
    }


def _create_git_worktree(
    source_root: Path,
    target_path: Path,
    branch: str,
    base_branch: str,
    existing_branch: bool,
) -> None:
    """Create the Git worktree attached to a new or existing branch."""
    if target_path.exists():
        raise SystemExit(f"Error: target worktree path already exists: {target_path}")

    if existing_branch:
        _run(["git", "worktree", "add", str(target_path), branch], cwd=source_root)
    else:
        _run(
            ["git", "worktree", "add", str(target_path), "-b", branch, base_branch],
            cwd=source_root,
        )


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for worktree provisioning."""
    parser = argparse.ArgumentParser(
        description="Provision a self-contained CXAS Git worktree with real local configs and instructions."
    )
    parser.add_argument(
        "--branch",
        required=True,
        help="Target Git branch name (e.g. calima/features/uc2-devoluciones or core/features/my-skill).",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="Base ref for creating the new branch (default: origin/<project>/env/dev or origin/core/main).",
    )
    parser.add_argument(
        "--existing-branch",
        action="store_true",
        help="Attach worktree to an already-existing branch instead of creating a new one.",
    )
    parser.add_argument(
        "--path",
        default=None,
        help="Explicit target directory path for the worktree (default: sibling folder next to main repo).",
    )
    parser.add_argument(
        "--source-workspace",
        default=None,
        help="Workspace root to run git from (default: current git toplevel).",
    )
    parser.add_argument(
        "--config-source",
        default=None,
        help="Optional workspace path to copy gitignored local configs from (environment.json, gecx-config.json, .venv).",
    )
    parser.add_argument(
        "--app-dir",
        default=None,
        help="Project app directory (auto-resolved from branch namespace and project-branches.yml if omitted).",
    )
    parser.add_argument(
        "--skip-venv",
        action="store_true",
        help="Skip creating a local `.venv/` inside the worktree (for dry-run/testing only).",
    )
    parser.add_argument(
        "--skip-cxas-branch",
        action="store_true",
        help="Skip calling `cxas branch`; still writes isolated `gecx-config.json` with empty `deployed_app_id`.",
    )
    parser.add_argument(
        "--cxas-source-app",
        default=None,
        help="Source CXAS app name or ID to branch from (defaults to base gecx-config.json).",
    )
    parser.add_argument(
        "--cxas-app-name",
        default=None,
        help="Explicit display name for the isolated CXAS branch app.",
    )
    parser.add_argument(
        "--cxas-app-id",
        default=None,
        help="Pre-existing isolated CXAS branch app UUID (skips calling `cxas branch`).",
    )
    parser.add_argument(
        "--instructions-file",
        default=None,
        help="Relative path inside the worktree for the instructions file (default: .worktree-instructions.md).",
    )
    parser.add_argument(
        "--instructions-from",
        default=None,
        help="Path to an existing Markdown file to copy as the worktree instructions file.",
    )
    parser.add_argument("--title", default=None, help="Task title for the instructions file.")
    parser.add_argument("--purpose", default=None, help="Functional purpose for the instructions file.")
    parser.add_argument(
        "--owned-files",
        action="append",
        default=[],
        help="File or glob owned exclusively by this worktree (repeatable).",
    )
    parser.add_argument(
        "--forbidden-files",
        action="append",
        default=[],
        help="File or glob forbidden in this worktree to avoid parallel conflicts (repeatable).",
    )
    parser.add_argument("--prd-refs", default=None, help="PRD section/REQ references.")
    parser.add_argument("--tdd-refs", default=None, help="TDD section references.")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Run `git fetch origin` before creating the worktree.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print structured JSON summary to stdout.",
    )
    return parser


def main() -> int:
    """CLI entry point for provisioning and verifying a self-contained worktree."""
    parser = _build_parser()
    args = parser.parse_args()

    skill_root = Path(__file__).resolve().parent.parent
    source_root = (
        Path(args.source_workspace).resolve()
        if args.source_workspace
        else _git_toplevel()
    )
    project, category, slug = _parse_branch_metadata(args.branch)
    app_dir = _resolve_project_app_dir(source_root, project, args.app_dir)
    target_pr_branch = _resolve_target_pr_branch(project, category)

    # Optionally refresh remote refs so base branch is up to date.
    if args.fetch:
        _run(["git", "fetch", "origin"], cwd=source_root)

    # Resolve base branch default when creating a new branch.
    base_branch = args.base
    if not base_branch and not args.existing_branch:
        candidate_base = f"origin/{target_pr_branch}"
        verify_proc = _run(
            ["git", "rev-parse", "--verify", candidate_base],
            cwd=source_root,
            check=False,
        )
        base_branch = candidate_base if verify_proc.returncode == 0 else "HEAD"
    base_branch = base_branch or args.branch

    target_path = (
        Path(args.path).resolve()
        if args.path
        else _compute_default_worktree_path(source_root, project, slug)
    )
    candidates = _discover_config_sources(
        source_root,
        project,
        Path(args.config_source) if args.config_source else None,
    )

    # 1. Create Git worktree.
    _create_git_worktree(
        source_root=source_root,
        target_path=target_path,
        branch=args.branch,
        base_branch=base_branch,
        existing_branch=args.existing_branch,
    )

    # 2. Provision real local `.venv/` (never a symlink).
    venv_info = _provision_real_venv(target_path, candidates, skip_venv=args.skip_venv)

    # 3. Copy hidden & local configuration files/folders as real local copies.
    provisioned_configs = _provision_hidden_and_local_configs(
        target_path, candidates, app_dir
    )

    # 4. Create isolated `gecx-config.json` and optionally branch a CXAS app.
    cxas_info = _provision_gecx_config_and_branch_app(
        target_root=target_path,
        candidates=candidates,
        app_dir=app_dir,
        slug=slug,
        cxas_source_app=args.cxas_source_app,
        cxas_app_name=args.cxas_app_name,
        cxas_app_id=args.cxas_app_id,
        skip_cxas_branch=args.skip_cxas_branch,
    )

    # 5. Generate concrete task instructions file inside the worktree.
    instructions_path = _provision_instructions_file(
        target_root=target_path,
        skill_root=skill_root,
        project=project,
        app_dir=app_dir,
        branch=args.branch,
        base_branch=base_branch,
        target_pr_branch=target_pr_branch,
        slug=slug,
        cxas_app_name=cxas_info.get("app_name", ""),
        cxas_app_id=cxas_info.get("app_id", ""),
        explicit_path=args.instructions_file,
        instructions_from=Path(args.instructions_from).resolve()
        if args.instructions_from
        else None,
        title=args.title,
        purpose=args.purpose,
        owned_files=args.owned_files,
        forbidden_files=args.forbidden_files,
        prd_refs=args.prd_refs,
        tdd_refs=args.tdd_refs,
    )

    # 6. Run self-containment verification audit.
    audit = _verify_worktree(
        target_root=target_path,
        app_dir=app_dir,
        instructions_path=instructions_path,
        skip_venv=args.skip_venv,
    )

    summary = {
        "worktree_path": str(target_path),
        "branch": args.branch,
        "base_branch": base_branch,
        "target_pr_branch": target_pr_branch,
        "project": project,
        "app_dir": app_dir,
        "venv": venv_info,
        "provisioned_configs": provisioned_configs,
        "cxas": cxas_info,
        "instructions_file": str(instructions_path),
        "audit": audit,
    }

    if args.as_json:
        print(json.dumps(summary, indent=2))
    else:
        print("=========================================")
        print(" CXAS Worktree Provisioned")
        print("=========================================")
        print(f"Path:         {target_path}")
        print(f"Branch:       {args.branch} (base: {base_branch})")
        print(f"Project/Dir:  {project} ({app_dir or '.'})")
        print(f"Venv:         {venv_info.get('status')} ({venv_info.get('mode', 'n/a')})")
        print(f"Configs:      {', '.join(provisioned_configs) or 'none'}")
        print(
            f"CXAS App:     {cxas_info.get('app_name') or 'n/a'} "
            f"(id={cxas_info.get('app_id') or 'pending'}, status={cxas_info.get('status')})"
        )
        print(f"Instructions: {instructions_path}")
        print(
            f"Audit:        {'PASS' if audit['ok'] else 'FAIL'} "
            f"(symlinks={len(audit['symlink_violations'])}, "
            f"venv_ok={audit['venv_ok']}, tracked_secrets={len(audit['tracked_secrets'])})"
        )

    return 0 if audit["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
