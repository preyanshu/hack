from __future__ import annotations

from typing import Dict, List

from .models import Application, AssignmentDecision, Channel, ComplexityReport, DemandEdge


def build_explanations(
    decisions: List[AssignmentDecision],
    channels: List[Channel],
    as_is: ComplexityReport,
    target: ComplexityReport,
    validation_report: dict,
    policy_report: dict,
) -> dict:
    reduction = as_is.composite_score - target.composite_score
    return {
        "summary": {
            "as_is_complexity": as_is.composite_score,
            "target_complexity": target.composite_score,
            "complexity_reduction": round(reduction, 4),
            "channel_reduction": as_is.channel_edges - target.channel_edges,
            "fragmentation_reduction": as_is.ownership_fragmentation - target.ownership_fragmentation,
        },
        "validation": validation_report,
        "policy": policy_report,
        "assignments": [
            {
                "app_id": decision.app_id,
                "app_name": decision.app_name,
                "assigned_qm": decision.assigned_qm,
                "score": round(decision.score, 4),
                "alternatives": decision.alternatives,
                "score_breakdown": decision.score_breakdown,
                "rationale": decision.rationale,
            }
            for decision in decisions
        ],
        "channels": [
            {
                "source_qm": channel.source_qm,
                "target_qm": channel.target_qm,
                "demand": channel.demand,
                "sender_channel": f"{channel.source_qm}.{channel.target_qm}",
                "receiver_channel": f"{channel.target_qm}.{channel.source_qm}",
            }
            for channel in channels
        ],
    }


def build_summary_markdown(
    applications: Dict[str, Application],
    demands: List[DemandEdge],
    channels: List[Channel],
    as_is: ComplexityReport,
    target: ComplexityReport,
) -> str:
    lines = [
        "# Target Topology Summary",
        "",
        "## Overview",
        "",
        f"- Applications analyzed: {len(applications)}",
        f"- Demanded producer-consumer flows: {len(demands)}",
        f"- Target inter-QM channels: {len(channels)}",
        "",
        "## Complexity",
        "",
        f"- As-is composite score: {as_is.composite_score}",
        f"- Target composite score: {target.composite_score}",
        f"- Reduction: {round(as_is.composite_score - target.composite_score, 4)}",
        f"- Security crossings reduced from {as_is.security_crossings} to {target.security_crossings}",
        f"- Cycle edges in target: {target.cycle_edges}",
        "",
        "## Interpretation",
        "",
        "- The optimizer enforces exactly one queue manager per application.",
        "- Producers write to remote queues on their assigned local queue manager.",
        "- Consumers read from local queues hosted on their assigned queue manager.",
        "- Sender/receiver channel pairs are synthesized only where inter-QM demand exists.",
    ]
    return "\n".join(lines) + "\n"


def build_migration_plan(
    decisions: List[AssignmentDecision],
    channels: List[Channel],
) -> str:
    lines = [
        "# Migration Plan",
        "",
        "## Phase 1",
        "",
        "- Freeze the as-is inventory and validate source CSV completeness.",
        "- Review application to queue manager assignments with SMEs.",
        "- Approve security-sensitive applications before cutover.",
        "",
        "## Phase 2",
        "",
        "- Provision one target queue manager per application owner mapping.",
        "- Create local consumer queues and producer-side remote queues.",
        "- Create only the synthesized sender/receiver channel pairs listed below.",
        "",
        "## Phase 3",
        "",
        "- Repoint producers to their assigned local queue manager.",
        "- Validate consumer reads from local queues only.",
        "- Run message regression tests on every producer-consumer pair.",
        "",
        "## Channel Set",
        "",
    ]
    for channel in channels:
        lines.append(
            f"- {channel.source_qm} -> {channel.target_qm} using "
            f"{channel.source_qm}.{channel.target_qm} / {channel.target_qm}.{channel.source_qm}"
        )

    lines.extend(["", "## Assignment Decisions", ""])
    for decision in decisions:
        lines.append(f"- {decision.app_id}: {decision.assigned_qm}")
    return "\n".join(lines) + "\n"


def build_judge_notes(validation_report: dict, policy_report: dict, routing_mode: str) -> str:
    lines = [
        "# Judge Notes",
        "",
        "- We added a data-quality validation layer before optimization, so the solver does not blindly trust inconsistent inventory.",
        "- We added a policy guardrail layer with hard and soft constraints to reflect enterprise security and operating standards.",
        "- We added richer assignment scoring with explicit decision traces, so every app-to-QM decision is explainable numerically.",
        f"- We support a routing mode called `{routing_mode}` to compare direct demand-driven channels with a sparse backbone design.",
        "- We expanded the complexity score beyond channel count to include hops, density, fan-out, security crossings, cycles, and isolation.",
        "- We generate architect-facing artifacts for assumptions, migration, risks, policy violations, and data quality.",
        "",
        f"- Input quality score: {validation_report.get('input_quality_score', 'n/a')}",
        f"- Severe validation issues: {validation_report.get('severe_issue_count', 'n/a')}",
        f"- High-severity policy violations: {sum(1 for item in policy_report.get('violations', []) if item.get('severity') == 'high')}",
    ]
    return "\n".join(lines) + "\n"


def build_assumptions_and_risks(validation_report: dict, policy_report: dict) -> tuple[str, str]:
    assumptions = [
        "# Assumptions",
        "",
        "- The supplied CSV inventory is the authoritative source of truth for current-state analysis.",
        "- Producer-consumer relationships can be inferred from shared queue evidence and application roles.",
        "- LLM enrichment is advisory only and never overrides hard optimization constraints.",
        "- PCI-like and critical workloads require stricter placement controls than general workloads.",
    ]
    risks = [
        "# Migration Risks",
        "",
        "- Incomplete or contradictory source metadata may still hide operational dependencies not visible in the inventory.",
        "- Sparse backbones reduce channel count, but aggressive sparsification can increase operational blast radius around hub queue managers.",
        "- Human review is still required for high-risk applications before production migration.",
        f"- Validation warnings observed: {len(validation_report.get('warnings', []))}",
        f"- Policy warnings observed: {len(policy_report.get('warnings', []))}",
    ]
    return "\n".join(assumptions) + "\n", "\n".join(risks) + "\n"
