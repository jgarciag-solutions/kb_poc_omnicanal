"""Unit and integration tests for `cxas-worktree-provisioner/scripts/create_worktree.py`."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "create_worktree.py"


def _load_module():
    """Dynamically load `create_worktree.py` as a Python module for direct testing."""
    spec = importlib.util.spec_from_file_location("create_worktree", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    """Run a git command inside a test repository and return stripped stdout."""
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _create_fixture_repo(tmp_path: Path) -> Path:
    """Create a realistic temporary Git repository with hidden/local configs and symlinks."""
    repo = tmp_path / "CXAS-Demo"
    repo.mkdir()
    _git(repo, "init", "-b", "calima/env/dev")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")

    # Tracked repository structure (.gitignore, .github, .agents, .gemini, .claude, app).
    (repo / ".gitignore").write_text(
        "\n".join(
            [
                ".venv/",
                ".active-project",
                ".worktree-instructions.md",
                "gecx-config.json",
                "environment.json",
                "environment.*.json",
                ".env",
                ".gemini/agents",
                ".vscode/",
                "eval-reports/",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".github").mkdir()
    (repo / ".github" / "project-branches.yml").write_text(
        "projects:\n  calima:\n    directory: cxas-roadshow-calima\n",
        encoding="utf-8",
    )
    (repo / ".agents" / "skills").mkdir(parents=True)
    (repo / ".gemini").mkdir()
    (repo / ".gemini" / "settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.json").write_text('{"permissions": {}}\n', encoding="utf-8")

    app_dir = repo / "cxas-roadshow-calima"
    (app_dir / "cxas_app").mkdir(parents=True)
    (app_dir / "cxas_app" / "app.json").write_text(
        json.dumps(
            {
                "displayName": "calima",
                "variableDeclarations": [
                    {"name": "backend_env", "schema": {"type": "STRING", "default": "$backend_env"}}
                ],
            }
        ),
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat(calima): initial fixture")

    # Gitignored local/hidden files (including an external symlink to verify dereferencing).
    external_dir = tmp_path / "external_secret_src"
    external_dir.mkdir()
    (external_dir / "real.env").write_text("SAMPLE_KEY=123\n", encoding="utf-8")
    os.symlink(external_dir / "real.env", repo / ".env")

    (repo / ".active-project").write_text("cxas-roadshow-calima\n", encoding="utf-8")
    (repo / ".gemini" / "agents").mkdir()
    (repo / ".gemini" / "agents" / "custom.md").write_text("# custom agent\n", encoding="utf-8")
    (repo / ".vscode").mkdir()
    (repo / ".vscode" / "settings.json").write_text('{"editor.tabSize": 2}\n', encoding="utf-8")

    (app_dir / "environment.json").write_text(
        json.dumps(
            {
                "app": {
                    "variableDeclarations": [
                        {"name": "backend_env", "schema": {"type": "STRING", "default": "dev"}}
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    (app_dir / "gecx-config.json").write_text(
        json.dumps(
            {
                "gcp_project_id": "emergya-demos",
                "location": "us",
                "app_name": "cxas-roadshow-calima",
                "deployed_app_id": "11111111-2222-3333-4444-555555555555",
                "app_dir": "cxas_app/",
            }
        ),
        encoding="utf-8",
    )
    return repo


def test_parse_branch_metadata_patterns() -> None:
    """Verify project, category, and slug extraction across standard branch formats."""
    mod = _load_module()
    assert mod._parse_branch_metadata("calima/features/uc2-devoluciones") == (
        "calima",
        "features",
        "uc2-devoluciones",
    )
    assert mod._parse_branch_metadata("core/features/worktree-skill") == (
        "core",
        "features",
        "worktree-skill",
    )
    assert mod._parse_branch_metadata("calima/fixes/hotfix-auth") == (
        "calima",
        "fixes",
        "hotfix-auth",
    )


def test_provision_worktree_real_files_zero_symlinks_and_instructions(tmp_path: Path) -> None:
    """Verify worktree provisioning creates real files, isolates gecx-config, and writes instructions."""
    repo = _create_fixture_repo(tmp_path)
    target_wt = tmp_path / "CXAS-Demo-calima-uc2-returns"

    # Run create_worktree.py end-to-end (skipping network/venv install in fast unit test).
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--source-workspace",
            str(repo),
            "--branch",
            "calima/features/uc2-returns",
            "--base",
            "calima/env/dev",
            "--path",
            str(target_wt),
            "--skip-venv",
            "--skip-cxas-branch",
            "--title",
            "Flujo de devoluciones",
            "--purpose",
            "Implementar subagente de devoluciones con validación determinista.",
            "--owned-files",
            "cxas_app/agents/devoluciones_agent/*",
            "--forbidden-files",
            "cxas_app/agents/root_agent/*",
            "--prd-refs",
            "cxas-roadshow-calima/prd.md (Sección devoluciones)",
            "--tdd-refs",
            "cxas-roadshow-calima/tdd.md (Sección 4.2)",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)

    # Audit must pass with zero symlinks and zero tracked secrets.
    assert summary["audit"]["ok"] is True
    assert summary["audit"]["symlink_violations"] == []
    assert summary["audit"]["tracked_secrets"] == []

    # Verify all hidden and local config files exist as real files/dirs (not symlinks).
    for rel in [
        ".active-project",
        ".env",
        ".gemini/settings.json",
        ".gemini/agents/custom.md",
        ".claude/settings.json",
        ".vscode/settings.json",
        "cxas-roadshow-calima/environment.json",
        "cxas-roadshow-calima/gecx-config.json",
        "cxas-roadshow-calima/eval-reports",
        ".worktree-instructions.md",
    ]:
        full = target_wt / rel
        assert full.exists(), f"Missing provisioned path: {rel}"
        assert not full.is_symlink(), f"Provisioned path must not be a symlink: {rel}"

    # Verify project `todos/` was NOT polluted by default.
    assert not (target_wt / "cxas-roadshow-calima" / "todos").exists()

    # Verify `.active-project` targets the project directory.
    assert (target_wt / ".active-project").read_text(encoding="utf-8").strip() == "cxas-roadshow-calima"

    # Verify `gecx-config.json` uses isolated app name and NEVER leaks source deployed_app_id.
    cfg = json.loads((target_wt / "cxas-roadshow-calima" / "gecx-config.json").read_text(encoding="utf-8"))
    assert cfg["app_name"] == "cxas-roadshow-calima-uc2-returns"
    assert cfg["deployed_app_id"] == ""

    # Verify instructions file contains concrete title, purpose, scope, pre-flight skills, and zero empty placeholders.
    todo_text = (target_wt / ".worktree-instructions.md").read_text(encoding="utf-8")
    assert "Flujo de devoluciones" in todo_text
    assert "cxas_app/agents/devoluciones_agent/*" in todo_text
    assert "cxas_app/agents/root_agent/*" in todo_text
    assert ".agents/skills/cxas-agent-foundry/SKILL.md" in todo_text
    assert ".agents/skills/cxas-sim-eval/SKILL.md" in todo_text
    assert "No duplica ni sustituye a `prd.md` ni a `tdd.md`" in todo_text
    assert "COMPLETAR" not in todo_text


def test_synthesize_environment_json_when_missing(tmp_path: Path) -> None:
    """Verify `environment.json` is synthesized from `app.json` when absent in source."""
    repo = _create_fixture_repo(tmp_path)
    (repo / "cxas-roadshow-calima" / "environment.json").unlink()
    target_wt = tmp_path / "CXAS-Demo-calima-synth"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--source-workspace",
            str(repo),
            "--branch",
            "calima/features/synth",
            "--base",
            "calima/env/dev",
            "--path",
            str(target_wt),
            "--skip-venv",
            "--skip-cxas-branch",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)
    assert summary["audit"]["ok"] is True

    env_file = target_wt / "cxas-roadshow-calima" / "environment.json"
    assert env_file.is_file() and not env_file.is_symlink()
    env_data = json.loads(env_file.read_text(encoding="utf-8"))
    assert env_data["app"]["variableDeclarations"][0]["name"] == "backend_env"


def test_core_worktree_uses_root_instructions_file(tmp_path: Path) -> None:
    """Verify `core/features/*` worktrees write `.worktree-instructions.md` at repo root."""
    repo = _create_fixture_repo(tmp_path)
    target_wt = tmp_path / "CXAS-Demo-new-skill"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--source-workspace",
            str(repo),
            "--branch",
            "core/features/new-skill",
            "--base",
            "calima/env/dev",
            "--path",
            str(target_wt),
            "--skip-venv",
            "--skip-cxas-branch",
            "--title",
            "Nueva skill core",
            "--purpose",
            "Añadir automatización compartida.",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)
    assert summary["audit"]["ok"] is True
    assert Path(summary["instructions_file"]) == target_wt / ".worktree-instructions.md"
    assert (target_wt / ".worktree-instructions.md").is_file()


def test_discover_declarative_install_args(tmp_path: Path) -> None:
    """Verify declarative manifest discovery for cxas-scrapi and service requirements."""
    mod = _load_module()

    # Empty repo yields no declarative args.
    assert mod._discover_declarative_install_args(tmp_path) == []

    # cxas-scrapi pyproject.toml + services/*/requirements.txt
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "cxas-scrapi"\n', encoding="utf-8")
    svc_req = tmp_path / "services" / "calima-api" / "requirements.txt"
    svc_req.parent.mkdir(parents=True, exist_ok=True)
    svc_req.write_text("fastapi\n", encoding="utf-8")

    args = mod._discover_declarative_install_args(tmp_path)
    assert args == ["-e", str(tmp_path), "rich", "InquirerPy", "pytest", "pyyaml", "-r", str(svc_req)]


def test_provision_real_venv_prefers_declarative_then_falls_back(tmp_path: Path, monkeypatch) -> None:
    """Verify _provision_real_venv prefers declarative manifests and falls back to source_venv."""
    mod = _load_module()
    target = tmp_path / "wt"
    target.mkdir()
    (target / "pyproject.toml").write_text('[project]\nname = "cxas-scrapi"\n', encoding="utf-8")
    source_venv = tmp_path / ".venv"
    (source_venv / "bin").mkdir(parents=True)
    (source_venv / "bin" / "python").write_text("", encoding="utf-8")

    calls: list[list[str]] = []

    def fake_run(cmd, cwd=None, check=True):
        calls.append(list(cmd))
        # Simulate offline failure on first declarative attempt, then online success.
        if "pip" in cmd and "install" in cmd and "--offline" in cmd:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="offline miss")
        if "pip" in cmd and "freeze" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="pkg==1.0.0\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="3.12\n", stderr="")

    monkeypatch.setattr(mod.shutil, "which", lambda name: "/usr/local/bin/uv" if name == "uv" else None)
    monkeypatch.setattr(mod, "_run", fake_run)

    res = mod._provision_real_venv(target, [tmp_path], skip_venv=False)
    assert res["status"] == "created"
    assert res["mode"] == "uv-declarative-online"
    assert not any("freeze" in c for c in calls)

    # Without manifests, it should fall back to source_venv pip freeze.
    (target / "pyproject.toml").unlink()
    calls.clear()

    def fake_run_offline_ok(cmd, cwd=None, check=True):
        calls.append(list(cmd))
        if "pip" in cmd and "freeze" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="pkg==1.0.0\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="3.12\n", stderr="")

    monkeypatch.setattr(mod, "_run", fake_run_offline_ok)
    res_fallback = mod._provision_real_venv(target, [tmp_path], skip_venv=False)
    assert res_fallback["mode"] == "uv-offline (1 pkgs)"
    assert any("freeze" in c for c in calls)



def test_audit_allows_internal_symlinks_and_flags_escaping_ones(tmp_path: Path) -> None:
    """Verify tracked relative links inside the worktree pass the audit and escaping links fail it."""
    repo = _create_fixture_repo(tmp_path)

    # Track a skill plus the relative link that exposes it to Claude Code.
    skill_dir = repo / ".agents" / "skills" / "demo-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: demo-skill\n---\n", encoding="utf-8")
    (repo / ".claude" / "skills").mkdir()
    os.symlink("../../.agents/skills/demo-skill", repo / ".claude" / "skills" / "demo-skill")
    _git(repo, "add", ".agents", ".claude")
    _git(repo, "commit", "-m", "feat: expose demo skill to Claude Code")

    target_wt = tmp_path / "CXAS-Demo-calima-skill-links"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--source-workspace",
            str(repo),
            "--branch",
            "calima/features/skill-links",
            "--base",
            "calima/env/dev",
            "--path",
            str(target_wt),
            "--skip-venv",
            "--skip-cxas-branch",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)

    # The internal link is checked out as a link and resolves inside the new worktree.
    link = target_wt / ".claude" / "skills" / "demo-skill"
    assert summary["audit"]["ok"] is True
    assert summary["audit"]["symlink_violations"] == []
    assert link.is_symlink()
    assert (link / "SKILL.md").resolve() == (
        target_wt / ".agents" / "skills" / "demo-skill" / "SKILL.md"
    ).resolve()

    # A link that leaves the worktree must be reported by the audit.
    outside = tmp_path / "outside-skill"
    outside.mkdir()
    os.symlink(outside, target_wt / ".claude" / "skills" / "leaky-skill")
    mod = _load_module()
    audit = mod._verify_worktree(
        target_wt,
        "cxas-roadshow-calima",
        target_wt / ".worktree-instructions.md",
        skip_venv=True,
    )
    assert audit["ok"] is False
    assert audit["symlink_violations"] == [".claude/skills/leaky-skill"]
