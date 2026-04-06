from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .models import Application, Channel, ComplexityReport, DemandEdge, LLMEnrichment


def as_is_fragmentation(applications: Dict[str, Application]) -> int:
    return sum(max(len(app.observed_qms) - 1, 0) for app in applications.values())


def target_fragmentation(applications: Dict[str, Application]) -> int:
    _ = applications
    return 0


def _density(node_count: int, edge_count: int) -> float:
    if node_count <= 1:
        return 0.0
    return edge_count / float(node_count * (node_count - 1))


def _avg_hops(channels: List[Channel], demands: List[DemandEdge], assignments: Dict[str, str]) -> float:
    if not demands:
        return 0.0
    channel_lookup = {(channel.source_qm, channel.target_qm): channel for channel in channels}
    fanout = defaultdict(set)
    for channel in channels:
        fanout[channel.source_qm].add(channel.target_qm)
    total = 0.0
    for edge in demands:
        source_qm = assignments[edge.producer_app_id]
        target_qm = assignments[edge.consumer_app_id]
        if source_qm == target_qm:
            total += 0.0
        elif (source_qm, target_qm) in channel_lookup:
            total += channel_lookup[(source_qm, target_qm)].hops
        else:
            common = fanout[source_qm].intersection({candidate.source_qm for candidate in channels if candidate.target_qm == target_qm})
            total += 2.0 if common else 3.0
    return total / len(demands)


def _fan_out(channels: List[Channel]) -> int:
    counts = defaultdict(int)
    for channel in channels:
        counts[channel.source_qm] += 1
    return max(counts.values(), default=0)


def _security_crossings(
    demands: List[DemandEdge],
    assignments: Dict[str, str],
    enrichments: Dict[str, LLMEnrichment],
) -> int:
    count = 0
    for edge in demands:
        if assignments[edge.producer_app_id] == assignments[edge.consumer_app_id]:
            continue
        left = enrichments.get(edge.producer_app_id)
        right = enrichments.get(edge.consumer_app_id)
        if left and right and left.inferred_risk_level != right.inferred_risk_level:
            count += 1
    return count


def _cycle_edges(channels: List[Channel]) -> int:
    pairs = {(channel.source_qm, channel.target_qm) for channel in channels}
    return sum(1 for source, target in pairs if (target, source) in pairs)


def _isolated_apps(applications: Dict[str, Application], demands: List[DemandEdge]) -> int:
    active = set()
    for edge in demands:
        active.add(edge.producer_app_id)
        active.add(edge.consumer_app_id)
    return sum(1 for app_id in applications if app_id not in active)


def build_as_is_report(
    applications: Dict[str, Application],
    demands: List[DemandEdge],
    enrichments: Dict[str, LLMEnrichment],
) -> ComplexityReport:
    qm_names = {qm for app in applications.values() for qm in app.observed_qms}
    demand_edges = len(demands)
    channel_edges = demand_edges
    density = _density(len(qm_names), channel_edges)
    avg_hops = 1.0 if demand_edges else 0.0
    max_fan_out = max((len(app.observed_qms) for app in applications.values()), default=0)
    fragmentation = as_is_fragmentation(applications)
    security_crossings = demand_edges
    cycle_edges = 0
    isolated_apps = _isolated_apps(applications, demands)
    composite = (
        2.5 * channel_edges
        + 10.0 * avg_hops
        + 25.0 * density
        + 4.0 * max_fan_out
        + 6.0 * fragmentation
        + 3.0 * security_crossings
        + 1.5 * cycle_edges
        + 2.0 * isolated_apps
    )
    return ComplexityReport(
        layer="as_is",
        app_count=len(applications),
        qm_count=len(qm_names),
        demand_edges=demand_edges,
        channel_edges=channel_edges,
        graph_density=round(density, 4),
        avg_hops=round(avg_hops, 4),
        max_fan_out=max_fan_out,
        ownership_fragmentation=fragmentation,
        security_crossings=security_crossings,
        cycle_edges=cycle_edges,
        isolated_apps=isolated_apps,
        composite_score=round(composite, 4),
    )


def build_target_report(
    applications: Dict[str, Application],
    demands: List[DemandEdge],
    assignments: Dict[str, str],
    channels: List[Channel],
    enrichments: Dict[str, LLMEnrichment],
) -> ComplexityReport:
    qm_names = set(assignments.values())
    demand_edges = len(demands)
    channel_edges = len(channels)
    density = _density(len(qm_names), channel_edges)
    avg_hops = _avg_hops(channels, demands, assignments)
    max_fan_out = _fan_out(channels)
    fragmentation = target_fragmentation(applications)
    security_crossings = _security_crossings(demands, assignments, enrichments)
    cycle_edges = _cycle_edges(channels)
    isolated_apps = _isolated_apps(applications, demands)
    composite = (
        2.5 * channel_edges
        + 10.0 * avg_hops
        + 25.0 * density
        + 4.0 * max_fan_out
        + 6.0 * fragmentation
        + 3.0 * security_crossings
        + 1.5 * cycle_edges
        + 2.0 * isolated_apps
    )
    return ComplexityReport(
        layer="target",
        app_count=len(applications),
        qm_count=len(qm_names),
        demand_edges=demand_edges,
        channel_edges=channel_edges,
        graph_density=round(density, 4),
        avg_hops=round(avg_hops, 4),
        max_fan_out=max_fan_out,
        ownership_fragmentation=fragmentation,
        security_crossings=security_crossings,
        cycle_edges=cycle_edges,
        isolated_apps=isolated_apps,
        composite_score=round(composite, 4),
    )
