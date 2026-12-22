#!/usr/bin/env python3
"""Run CXAS golden evaluations in parallel batches using cxas-scrapi's reporting engine."""

from __future__ import annotations

import argparse
import pathlib
import sys

from cxas_scrapi.utils.reporting import generate_combined_report_from_dir


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run CXAS golden evaluations in batched parallel mode."
    )
    parser.add_argument("--app-name", required=True, help="Full CXAS app resource name.")
    parser.add_argument("--app-dir", required=True, help="Local CXAS app directory.")
    parser.add_argument("--goldens-dir", required=True, help="Directory containing golden YAML files.")
    parser.add_argument("--output-dir", required=True, help="Output directory for reports.")
    parser.add_argument("--output", required=True, help="Output HTML report path.")
    parser.add_argument("--min-pass-rate", type=float, default=0.8, help="Minimum pass rate (0.0-1.0).")
    parser.add_argument("--golden-parallel", type=int, default=20, help="Number of goldens per platform batch.")
    parser.add_argument("--runs", type=int, default=1, help="Number of runs per golden.")
    parser.add_argument("--github-step-summary", action="store_true", help="Write summary to GITHUB_STEP_SUMMARY.")
    args = parser.parse_args()

    pathlib.Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    report_res = generate_combined_report_from_dir(
        output_dir=args.output_dir,
        app_name=args.app_name,
        output_path=args.output,
        run=True,
        app_dir=args.app_dir,
        goldens_dir=args.goldens_dir,
        include=["goldens"],
        runs=max(1, args.runs),
        golden_parallel=max(1, args.golden_parallel),
        min_pass_rate=args.min_pass_rate,
        github_step_summary=args.github_step_summary,
        return_gate_status=True,
    )

    gate_summary = None
    if isinstance(report_res, tuple):
        actual_output_path, gate_summary = report_res
    else:
        actual_output_path = report_res

    print(f"Combined goldens report generated at {actual_output_path}")
    if gate_summary is not None and not gate_summary.get("gate_passed", True):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
