#!/usr/bin/env python3
"""Upsert and run CXAS Simulation YAML cases as native CES Platform Scenario evaluations.

Uses standard `ces_v1beta.Evaluation.Scenario` via `create_evaluation` / `update_evaluation`
and `run_evaluation` (100% on-platform, zero Sessions API cost), avoiding the CXAS 2.0
`importEvaluations` `inline_source` REST field when not enabled on the target GCP project.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time
from typing import Any

import yaml
from cxas_scrapi.core.evaluations import Evaluations
from google.cloud import ces_v1beta
from google.protobuf import struct_pb2


def load_simulation_cases(simulation_dir: pathlib.Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    yaml_files = sorted(
        list(simulation_dir.glob("*.yaml")) + list(simulation_dir.glob("*.yml"))
    )
    for path in yaml_files:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        entries = data.get("evals") if isinstance(data, dict) else data
        if not isinstance(entries, list):
            continue
        for item in entries:
            if isinstance(item, dict) and item.get("name"):
                cases.append(item)
    return cases


def build_scenario_evaluation(tc: dict[str, Any]) -> ces_v1beta.Evaluation:
    name = str(tc["name"]).strip()
    tags = [str(t) for t in (tc.get("tags") or [])]
    steps = tc.get("steps") or []

    task_parts: list[str] = []
    max_turns = 10
    criteria_fallback: list[str] = []
    for idx, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            continue
        goal = (step.get("goal") or "").strip()
        guide = (step.get("response_guide") or "").strip()
        criteria = (step.get("success_criteria") or "").strip()
        if step.get("max_turns"):
            max_turns = max(max_turns, int(step["max_turns"]))
        prefix = f"Step {idx}: " if len(steps) > 1 else ""
        if goal:
            task_parts.append(f"{prefix}Goal: {goal}")
        if guide:
            task_parts.append(f"{prefix}User persona / response guide: {guide}")
        if criteria:
            criteria_fallback.append(criteria)

    task_text = "\n\n".join(task_parts) or str(tc.get("task") or tc.get("description") or name)
    rubrics = [str(e).strip() for e in (tc.get("expectations") or []) if str(e).strip()]
    if not rubrics:
        rubrics = criteria_fallback

    scenario_kwargs: dict[str, Any] = {
        "task": task_text,
        "max_turns": max_turns,
        "rubrics": rubrics,
    }

    session_params = tc.get("session_parameters") or tc.get("variable_overrides")
    if isinstance(session_params, dict) and session_params:
        s = struct_pb2.Struct()
        s.update(session_params)
        scenario_kwargs["variable_overrides"] = s

    return ces_v1beta.Evaluation(
        display_name=name,
        description=(tc.get("description") or f"Platform scenario from simulations YAML: {name}")[:500],
        tags=tags,
        scenario=ces_v1beta.Evaluation.Scenario(**scenario_kwargs),
    )


def wait_for_run(
    eval_client: Evaluations, run_name: str, timeout_seconds: int = 0
) -> ces_v1beta.EvaluationRun:
    deadline = (time.time() + timeout_seconds) if timeout_seconds > 0 else None
    terminal_states = {
        ces_v1beta.EvaluationRun.EvaluationRunState.COMPLETED,
        ces_v1beta.EvaluationRun.EvaluationRunState.ERROR,
        ces_v1beta.EvaluationRun.EvaluationRunState.CANCELLED,
    }
    while True:
        run_obj = eval_client.get_evaluation_run(run_name)
        if run_obj.state in terminal_states:
            return run_obj
        if deadline is not None and time.time() >= deadline:
            raise TimeoutError(
                f"Evaluation run {run_name} timed out after {timeout_seconds}s (state={run_obj.state.name})"
            )
        time.sleep(5)


def write_summary(
    rows: list[dict[str, Any]],
    passed_runs: int,
    total_runs: int,
    pass_rate: float,
    min_pass_rate: float,
    run_count: int,
    run_name: str,
) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    status_icon = "✅" if pass_rate >= min_pass_rate else "❌"
    lines = [
        f"### {status_icon} Platform Simulations (CES Scenarios — {run_count} runs/scenario)",
        f"- **Pass rate:** `{passed_runs}/{total_runs}` ({pass_rate * 100:.1f}%) — required: `{min_pass_rate * 100:.1f}%`",
        f"- **Evaluation run:** `{run_name}`",
        "",
        "| Scenario | Runs Passed | Status |",
        "| :--- | :--- | :--- |",
    ]
    for r in rows:
        icon = "✅" if r["passed_runs"] == r["total_runs"] else ("⚠️" if r["passed_runs"] > 0 else "❌")
        lines.append(f"| `{r['name']}` | `{r['passed_runs']}/{r['total_runs']}` | {icon} `{r['status']}` |")
    lines.append("")
    with open(summary_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _fetch_run_results(
    eval_client: Evaluations,
    display_name: str,
    run_name: str,
    run_count: int,
    max_attempts: int = 4,
    retry_delay_seconds: float = 2.5,
) -> list[Any]:
    """Fetch evaluation results for a scenario, retrying briefly for CES eventual consistency."""
    results: list[Any] = []
    matched: list[Any] = []
    for attempt in range(max_attempts):
        results = eval_client.list_evaluation_results(display_name) or []
        matched = (
            [res for res in results if getattr(res, "evaluation_run", "") == run_name]
            if run_name
            else []
        )
        if not run_name or len(matched) >= run_count or attempt == max_attempts - 1:
            break
        time.sleep(retry_delay_seconds)
    if not matched and results:
        matched = results[:run_count]
    return matched


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run CXAS simulation YAML cases as native CES Platform Scenario evaluations."
    )
    parser.add_argument("--app-name", required=True, help="Full CXAS app resource name.")
    parser.add_argument("--simulation-dir", required=True, help="Directory with simulation YAML files.")
    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=None,
        help="Optional scenario display name(s) to run (space- or comma-separated).",
    )
    parser.add_argument("--min-pass-rate", type=float, default=0.8, help="Minimum required pass rate (0.0-1.0).")
    parser.add_argument("--runs", type=int, default=3, help="Number of runs per simulation scenario.")
    parser.add_argument("--timeout", type=int, default=420, help="Timeout in seconds waiting for platform evaluation run (default: 420; 0 = wait indefinitely).")
    parser.add_argument("--output-json", default="", help="Optional path to write JSON results.")
    parser.add_argument("--github-step-summary", action="store_true", help="Write summary to GITHUB_STEP_SUMMARY.")
    args = parser.parse_args()

    sim_dir = pathlib.Path(args.simulation_dir)
    cases = load_simulation_cases(sim_dir)
    if args.scenarios:
        selected = {
            name.strip()
            for token in args.scenarios
            for name in token.split(",")
            if name.strip()
        }
        cases = [tc for tc in cases if str(tc.get("name", "")).strip() in selected]
        missing = sorted(selected - {str(tc.get("name", "")).strip() for tc in cases})
        if missing:
            print(f"Warning: requested scenario(s) not found in {sim_dir}: {', '.join(missing)}")
    if not cases:
        print(f"No simulation cases found in {sim_dir}; skipping.")
        return 0

    run_count = max(1, args.runs)
    print(f"Loaded {len(cases)} simulation scenario(s) from {sim_dir} (runs/scenario={run_count})")
    eval_client = Evaluations(app_name=args.app_name)
    existing = {e.display_name: e for e in eval_client.list_evaluations(app_name=args.app_name)}

    eval_resource_names: list[str] = []
    display_names: list[str] = []
    for tc in cases:
        ev = build_scenario_evaluation(tc)
        if ev.display_name in existing:
            ev.name = existing[ev.display_name].name
            saved = eval_client.update_evaluation(ev, app_name=args.app_name, replace=True)
            print(f"Updated scenario evaluation: {saved.display_name}")
        else:
            saved = eval_client.create_evaluation(ev, app_name=args.app_name)
            print(f"Created scenario evaluation: {saved.display_name}")
        eval_resource_names.append(saved.name)
        display_names.append(saved.display_name)

    print(f"Running {len(eval_resource_names)} scenario evaluation(s) x {run_count} run(s) on CXAS platform...")
    run_op = eval_client.run_evaluation(
        evaluations=eval_resource_names,
        app_name=args.app_name,
        modality="text",
        run_count=run_count,
    )
    timeout_val = args.timeout if args.timeout > 0 else None
    try:
        run_resp = run_op.result(timeout=timeout_val)
        run_name = getattr(run_resp, "evaluation_run", "") or ""
        if run_name:
            run_obj = wait_for_run(eval_client, run_name, args.timeout)
            print(f"Evaluation run finished: {run_name} (state={run_obj.state.name})")
    except Exception as exc:
        if "Timeout" in type(exc).__name__ or "timed out" in str(exc).lower():
            print(f"::error::Platform simulation run timed out after {args.timeout}s: {exc}")
            return 1
        raise

    rows: list[dict[str, Any]] = []
    total_passed_runs = 0
    total_runs = 0
    for dname in display_names:
        matched = _fetch_run_results(eval_client, dname, run_name, run_count)

        statuses = [res.evaluation_status.name for res in matched]
        sc_passed = sum(1 for s in statuses if s == "PASS")
        sc_total = len(statuses) if statuses else run_count
        total_passed_runs += sc_passed
        total_runs += sc_total

        if not statuses:
            summary_status = "MISSING"
        elif sc_passed == sc_total:
            summary_status = "PASS"
        elif sc_passed > 0:
            summary_status = "PARTIAL"
        else:
            summary_status = "FAIL"

        rows.append(
            {
                "name": dname,
                "passed_runs": sc_passed,
                "total_runs": sc_total,
                "status": summary_status,
                "run_statuses": statuses,
            }
        )
        print(f"  [{summary_status}] {dname} ({sc_passed}/{sc_total} runs)")

    pass_rate = total_passed_runs / total_runs if total_runs else 1.0
    print(
        f"\nPlatform Scenarios Result: {total_passed_runs}/{total_runs} runs passed "
        f"({pass_rate * 100:.1f}%, required >= {args.min_pass_rate * 100:.1f}%)"
    )

    if args.output_json:
        out_path = pathlib.Path(args.output_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "app_name": args.app_name,
                    "evaluation_run": run_name,
                    "run_count": run_count,
                    "passed_runs": total_passed_runs,
                    "total_runs": total_runs,
                    "pass_rate": pass_rate,
                    "min_pass_rate": args.min_pass_rate,
                    "scenarios": rows,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    if args.github_step_summary:
        write_summary(
            rows,
            total_passed_runs,
            total_runs,
            pass_rate,
            args.min_pass_rate,
            run_count,
            run_name,
        )

    return 0 if pass_rate >= args.min_pass_rate else 1


if __name__ == "__main__":
    sys.exit(main())
