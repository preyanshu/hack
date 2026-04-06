from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path

from .complexity import build_as_is_report, build_target_report
from .explain import (
    build_assumptions_and_risks,
    build_explanations,
    build_judge_notes,
    build_migration_plan,
    build_summary_markdown,
)
from .io import load_flow_records, write_csv, write_json, write_text
from .llm_enrichment import run_mock_llm_enrichment, serialize_enrichment_results, serialize_prompt_library
from .policy import evaluate_assignment_policies
from .optimizer import (
    assign_queue_managers,
    build_applications,
    build_target_rows,
    infer_demands,
    synthesize_sparse_backbone,
    synthesize_channels,
)
from .validation import validate_records
from .visualize import build_dot


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CAMEO MQ topology simplifier")
    parser.add_argument("--input", required=True, help="Path to as-is MQ CSV")
    parser.add_argument("--output-dir", default="artifacts/output", help="Directory for generated outputs")
    parser.add_argument("--docs-dir", default="artifacts/docs", help="Directory for generated docs")
    parser.add_argument(
        "--routing-mode",
        choices=["direct", "backbone"],
        default="direct",
        help="Channel synthesis strategy",
    )
    parser.add_argument(
        "--with-mock-llm",
        action="store_true",
        help="Generate mock LLM enrichment outputs and prompt artifacts",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    docs_dir = Path(args.docs_dir)

    records = load_flow_records(input_path)
    validation_report = validate_records(records)
    applications = build_applications(records)
    enrichments = run_mock_llm_enrichment(applications) if args.with_mock_llm else {}
    demands = infer_demands(records)
    assignments, decisions = assign_queue_managers(applications, demands, enrichments)
    channels = synthesize_channels(assignments, demands) if args.routing_mode == "direct" else synthesize_sparse_backbone(assignments, demands)
    policy_report = evaluate_assignment_policies(applications, assignments, enrichments)
    target_rows = build_target_rows(applications, demands, assignments, channels)

    as_is_report = build_as_is_report(applications, demands, enrichments)
    target_report = build_target_report(applications, demands, assignments, channels, enrichments)
    explanations = build_explanations(decisions, channels, as_is_report, target_report, validation_report, policy_report)
    summary_md = build_summary_markdown(applications, demands, channels, as_is_report, target_report)
    migration_plan = build_migration_plan(decisions, channels)
    judge_notes = build_judge_notes(validation_report, policy_report, args.routing_mode)
    assumptions_md, risks_md = build_assumptions_and_risks(validation_report, policy_report)
    dot_graph = build_dot(assignments, channels)

    write_csv(
        output_dir / "target_topology.csv",
        target_rows,
        [
            "producer_app_id",
            "consumer_app_id",
            "queue_name",
            "producer_qm",
            "consumer_qm",
            "producer_remote_q",
            "consumer_local_q",
            "xmit_q_name",
            "channel_sender",
            "channel_receiver",
            "flow_weight",
        ],
    )
    write_json(
        output_dir / "complexity_report.json",
        {
            "as_is": asdict(as_is_report),
            "target": asdict(target_report),
        },
    )
    write_json(output_dir / "explanations.json", explanations)
    write_json(output_dir / "data_quality_report.json", validation_report)
    write_json(output_dir / "policy_violations.json", policy_report)
    write_json(
        output_dir / "decision_trace.json",
        {"routing_mode": args.routing_mode, "assignments": explanations["assignments"], "channels": explanations["channels"]},
    )
    write_text(output_dir / "target_graph.dot", dot_graph)
    write_text(docs_dir / "topology_summary.md", summary_md)
    write_text(docs_dir / "migration_plan.md", migration_plan)
    write_text(docs_dir / "judge_notes.md", judge_notes)
    write_text(docs_dir / "assumptions.md", assumptions_md)
    write_text(docs_dir / "migration_risks.md", risks_md)
    write_text(
        docs_dir / "regression_test_plan.md",
        "# Regression Test Plan\n\n- Verify one queue manager per application.\n- Verify no channel objects for same-QM flows.\n- Verify deterministic sender/receiver naming.\n- Verify policy violations are emitted when PCI and non-PCI apps mix.\n- Compare direct and backbone routing outputs.\n",
    )
    write_text(
        docs_dir / "rollback_plan.md",
        "# Rollback Plan\n\n- Preserve as-is topology export before cutover.\n- Migrate by application cohort.\n- Validate queue reachability after each cohort.\n- If high-severity policy or regression failures appear, revert affected producers to prior queue managers.\n",
    )
    if args.with_mock_llm:
        write_json(output_dir / "llm_enrichment.json", serialize_enrichment_results(enrichments))
        write_json(docs_dir / "llm_prompt_library.json", serialize_prompt_library(applications))


if __name__ == "__main__":
    main()
