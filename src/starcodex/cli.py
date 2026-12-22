"""Command-line interface for the public StarCodex release."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .backends import CodexCLIBackend, DemoBackend
from .data import StarNetProcessor
from .data.trace_csv import convert_trace
from .harness import StarCodexHarness
from .models import MeasurementBatch
from .simulator import load_scenario, simulate


def demo_batch() -> MeasurementBatch:
    return MeasurementBatch(
        batch_id="demo-batch",
        metadata={
            "schema_changed": True,
            "missing_fields": ["handover_count"],
            "invalid_ratio": 0.08,
            "unknown_profile_ratio": 0.24,
            "unexplained_failures": 12,
            "feature_shift": True,
            "severe_session_cases": 4,
            "overestimation_cases": 8,
            "candidate_profiles": ["candidate-low-tail"],
            "candidate_features": ["longest-low-capacity-run"],
            "requested_outputs": ["benchmark_table", "case_study"],
        },
    )


def build_backend(args: argparse.Namespace):
    if args.backend == "demo":
        return DemoBackend()
    return CodexCLIBackend(
        model=args.model,
        reasoning_effort=args.reasoning_effort,
        timeout_s=args.timeout,
    )


def run_harness(args: argparse.Namespace, batch: MeasurementBatch) -> None:
    harness = StarCodexHarness(args.workspace, backend=build_backend(args))
    report = harness.process_batch(
        batch,
        max_tasks=args.max_tasks,
        repair_rounds=args.repair_rounds,
    )
    summary = {
        "batch_id": batch.batch_id,
        "detected_gaps": len(report["gaps"]),
        "accepted_artifacts": len(report["state"]["accepted_artifacts"]),
        "workspace": str(Path(args.workspace).resolve()),
    }
    print(json.dumps(summary, indent=2))


def cmd_demo(args: argparse.Namespace) -> None:
    run_harness(args, demo_batch())


def cmd_run(args: argparse.Namespace) -> None:
    payload = json.loads(Path(args.batch).read_text(encoding="utf-8"))
    batch = MeasurementBatch(
        batch_id=payload["batch_id"],
        data_path=payload.get("data_path"),
        metadata=payload.get("metadata", {}),
    )
    run_harness(args, batch)


def cmd_prepare_starnet(args: argparse.Namespace) -> None:
    processor = StarNetProcessor(
        segment_seconds=args.segment_seconds,
        min_throughput_samples=args.min_throughput_samples,
        min_latency_samples=args.min_latency_samples,
    )
    summary = processor.process(args.data_root, args.output)
    compact = {key: value for key, value in summary.items() if key != "run_audit"}
    print(json.dumps(compact, indent=2))


def cmd_convert_trace(args: argparse.Namespace) -> None:
    count = convert_trace(args.archive, args.member, args.output,
                          segment_seconds=args.segment_seconds, run_id=args.run_id)
    print(json.dumps({"observed_seconds": count, "output": args.output}, indent=2))


def cmd_simulate(args: argparse.Namespace) -> None:
    result = simulate(load_scenario(args.scenario))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


def add_harness_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--backend", choices=["demo", "codex"], default="demo")
    parser.add_argument("--model", default=None)
    parser.add_argument("--reasoning-effort", default=None)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--max-tasks", type=int, default=None)
    parser.add_argument("--repair-rounds", type=int, default=1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="StarCodex dynamic coding harness"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="run the complete workflow on a synthetic batch")
    add_harness_arguments(demo)
    demo.set_defaults(func=cmd_demo)

    run = commands.add_parser("run", help="process a measurement-batch JSON file")
    run.add_argument("--batch", required=True)
    add_harness_arguments(run)
    run.set_defaults(func=cmd_run)

    prepare = commands.add_parser(
        "prepare-starnet", help="build valid fixed-duration segments from StarNet zip files"
    )
    prepare.add_argument("--data-root", required=True)
    prepare.add_argument("--output", required=True)
    prepare.add_argument("--segment-seconds", type=int, default=600)
    prepare.add_argument("--min-throughput-samples", type=int, default=300)
    prepare.add_argument("--min-latency-samples", type=int, default=300)
    prepare.set_defaults(func=cmd_prepare_starnet)

    convert = commands.add_parser("convert-trace", help="prepare one StarNet run for the simulator")
    convert.add_argument("--archive", required=True)
    convert.add_argument("--member", required=True, help="path of network_measurements.log within the ZIP")
    convert.add_argument("--output", required=True)
    convert.add_argument("--segment-seconds", type=int, default=600)
    convert.add_argument("--run-id", default="run-1")
    convert.set_defaults(func=cmd_convert_trace)

    sim = commands.add_parser("simulate", help="simulate batch reporting and analysis repair")
    sim.add_argument("--scenario", required=True)
    sim.add_argument("--output", required=True, help="path to write the simulation JSON report")
    sim.set_defaults(func=cmd_simulate)

    args = parser.parse_args()
    try:
        args.func(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"starcodex: {error}\n")


if __name__ == "__main__":
    main()
