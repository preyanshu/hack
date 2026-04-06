from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Tuple

from .models import Application, AssignmentDecision, Channel, DemandEdge, FlowRecord, LLMEnrichment
from .normalize import canonical_token, normalize_text
from .policy import build_qm_metadata, candidate_penalties


def build_applications(records: List[FlowRecord]) -> Dict[str, Application]:
    apps: Dict[str, Application] = {}

    for record in records:
        app_id = record.app_id or canonical_token(record.primary_app_display or record.primary_app_name, "unknown_app")
        app_name = record.primary_app_name or record.primary_app_display or app_id
        app = apps.setdefault(
            app_id,
            Application(app_id=app_id, app_name=app_name, display_name=record.primary_app_display or app_name),
        )
        if record.neighborhood:
            app.neighborhoods[record.neighborhood] = app.neighborhoods.get(record.neighborhood, 0) + 1
        if record.line_of_business:
            app.line_of_businesses[record.line_of_business] = app.line_of_businesses.get(record.line_of_business, 0) + 1
        if record.data_classification:
            app.classifications[record.data_classification] = app.classifications.get(record.data_classification, 0) + 1
        if record.pci:
            app.pci_flags[record.pci] = app.pci_flags.get(record.pci, 0) + 1
        if record.queue_manager_name:
            app.observed_qms[record.queue_manager_name] = app.observed_qms.get(record.queue_manager_name, 0) + 1
        role = normalize_text(record.primary_app_role)
        if "producer" in role:
            app.producer_count += 1
        if "consumer" in role:
            app.consumer_count += 1

    return apps


def infer_demands(records: List[FlowRecord]) -> List[DemandEdge]:
    queue_to_producers: Dict[str, Counter[str]] = defaultdict(Counter)
    queue_to_consumers: Dict[str, Counter[str]] = defaultdict(Counter)
    queue_names: Dict[str, str] = {}

    for record in records:
        queue_key = record.remote_q_name or record.queue_name
        if not queue_key:
            continue
        queue_names[queue_key] = record.queue_name or queue_key
        app_id = record.app_id or canonical_token(record.primary_app_display or record.primary_app_name, "unknown_app")
        role = normalize_text(record.primary_app_role)
        if "producer" in role:
            queue_to_producers[queue_key][app_id] += 1
        if "consumer" in role:
            queue_to_consumers[queue_key][app_id] += 1

    demands: List[DemandEdge] = []
    for queue_key, producers in queue_to_producers.items():
        consumers = queue_to_consumers.get(queue_key, Counter())
        for producer_app, producer_weight in producers.items():
            for consumer_app, consumer_weight in consumers.items():
                weight = float(producer_weight + consumer_weight)
                demands.append(
                    DemandEdge(
                        producer_app_id=producer_app,
                        consumer_app_id=consumer_app,
                        queue_name=queue_names.get(queue_key, queue_key),
                        weight=weight,
                    )
                )
    return demands


def _dominant(counter_map: Dict[str, int], default: str) -> str:
    if not counter_map:
        return default
    return max(counter_map.items(), key=lambda item: item[1])[0]


def assign_queue_managers(
    applications: Dict[str, Application],
    demands: List[DemandEdge],
    enrichments: Dict[str, LLMEnrichment] | None = None,
) -> Tuple[Dict[str, str], List[AssignmentDecision]]:
    enrichments = enrichments or {}
    inbound_weight: Dict[str, float] = defaultdict(float)
    outbound_weight: Dict[str, float] = defaultdict(float)
    adjacency: Dict[str, Counter[str]] = defaultdict(Counter)

    for edge in demands:
        outbound_weight[edge.producer_app_id] += edge.weight
        inbound_weight[edge.consumer_app_id] += edge.weight
        adjacency[edge.producer_app_id][edge.consumer_app_id] += int(edge.weight)
        adjacency[edge.consumer_app_id][edge.producer_app_id] += int(edge.weight)

    assignments: Dict[str, str] = {}
    decisions: List[AssignmentDecision] = []
    qm_metadata = build_qm_metadata(applications, enrichments)
    qm_loads: Dict[str, int] = defaultdict(int)

    for app_id, app in applications.items():
        candidate_qms = set(app.observed_qms) or {f"QM_{app_id}"}
        candidate_qms.add(f"QM_{app_id}")

        dominant_neighborhood = _dominant(app.neighborhoods, "")
        dominant_lob = _dominant(app.line_of_businesses, "")

        scored_candidates: Dict[str, float] = {}
        score_breakdown: Dict[str, Dict[str, float]] = {}
        rejection_notes: Dict[str, List[str]] = {}
        for qm in candidate_qms:
            load_term = 0.3 * (inbound_weight.get(app_id, 0.0) + outbound_weight.get(app_id, 0.0))
            communication_penalty = 0.15 * sum(adjacency[app_id].values())
            hard_allowed, penalties, rationale = candidate_penalties(app, qm, enrichments, qm_loads, qm_metadata)
            if not hard_allowed:
                rejection_notes[qm] = rationale
                continue
            neighborhood_penalty = 0.0 if dominant_neighborhood else 1.0
            lob_penalty = 0.0 if dominant_lob else 0.5
            total = load_term + communication_penalty + neighborhood_penalty + lob_penalty + sum(penalties.values())
            scored_candidates[qm] = total
            score_breakdown[qm] = {
                "load_term": round(load_term, 4),
                "communication_penalty": round(communication_penalty, 4),
                "missing_neighborhood_penalty": round(neighborhood_penalty, 4),
                "missing_lob_penalty": round(lob_penalty, 4),
                **{key: round(value, 4) for key, value in penalties.items()},
            }

        if not scored_candidates:
            fallback_qm = f"QM_{app_id}"
            scored_candidates[fallback_qm] = 999.0
            score_breakdown[fallback_qm] = {"emergency_fallback_penalty": 999.0}
        assigned_qm = min(scored_candidates.items(), key=lambda item: (item[1], item[0]))[0]
        assignments[app_id] = assigned_qm
        qm_loads[assigned_qm] += 1

        rationale = [
            f"Assigned exactly one queue manager to satisfy the 1-QM-per-app constraint: {assigned_qm}.",
            f"Observed queue managers for the app: {sorted(app.observed_qms) or ['none']}.",
            f"Dominant neighborhood: {dominant_neighborhood or 'unknown'}, line of business: {dominant_lob or 'unknown'}.",
            f"Inbound demand={inbound_weight.get(app_id, 0.0):.1f}, outbound demand={outbound_weight.get(app_id, 0.0):.1f}.",
        ]
        if app_id in enrichments:
            rationale.append(
                f"LLM enrichment used as a soft signal only: role={enrichments[app_id].inferred_role}, "
                f"risk={enrichments[app_id].inferred_risk_level}, confidence={enrichments[app_id].confidence:.2f}."
            )
        if rejection_notes:
            rationale.append(f"Rejected candidate count due to hard policy checks: {len(rejection_notes)}.")
        decisions.append(
            AssignmentDecision(
                app_id=app_id,
                app_name=app.display_name or app.app_name,
                assigned_qm=assigned_qm,
                score=scored_candidates[assigned_qm],
                alternatives=dict(sorted(scored_candidates.items())),
                score_breakdown=score_breakdown,
                rationale=rationale,
            )
        )

    return assignments, decisions


def synthesize_channels(assignments: Dict[str, str], demands: List[DemandEdge]) -> List[Channel]:
    qm_demand: Dict[Tuple[str, str], float] = defaultdict(float)
    for edge in demands:
        source_qm = assignments[edge.producer_app_id]
        target_qm = assignments[edge.consumer_app_id]
        if source_qm == target_qm:
            continue
        qm_demand[(source_qm, target_qm)] += edge.weight

    channels = [
        Channel(source_qm=source_qm, target_qm=target_qm, demand=demand, hops=1, path=[source_qm, target_qm])
        for (source_qm, target_qm), demand in sorted(qm_demand.items())
    ]
    return channels


def synthesize_sparse_backbone(assignments: Dict[str, str], demands: List[DemandEdge]) -> List[Channel]:
    pair_demand: Dict[Tuple[str, str], float] = defaultdict(float)
    qm_total_demand: Dict[str, float] = defaultdict(float)
    for edge in demands:
        source_qm = assignments[edge.producer_app_id]
        target_qm = assignments[edge.consumer_app_id]
        if source_qm == target_qm:
            continue
        pair_demand[(source_qm, target_qm)] += edge.weight
        qm_total_demand[source_qm] += edge.weight
        qm_total_demand[target_qm] += edge.weight

    if not pair_demand:
        return []

    hub_qm = max(qm_total_demand.items(), key=lambda item: (item[1], item[0]))[0]
    direct_channels: List[Channel] = []
    added_pairs: set[Tuple[str, str]] = set()
    for (source_qm, target_qm), demand in sorted(pair_demand.items(), key=lambda item: (-item[1], item[0])):
        if demand >= 3.0 or hub_qm in (source_qm, target_qm):
            direct_channels.append(
                Channel(source_qm=source_qm, target_qm=target_qm, demand=demand, hops=1, path=[source_qm, target_qm])
            )
            added_pairs.add((source_qm, target_qm))

    for (source_qm, target_qm), demand in sorted(pair_demand.items(), key=lambda item: (-item[1], item[0])):
        if (source_qm, target_qm) in added_pairs:
            continue
        if source_qm != hub_qm and (source_qm, hub_qm) not in added_pairs:
            direct_channels.append(
                Channel(source_qm=source_qm, target_qm=hub_qm, demand=demand, hops=1, path=[source_qm, hub_qm])
            )
            added_pairs.add((source_qm, hub_qm))
        if target_qm != hub_qm and (hub_qm, target_qm) not in added_pairs:
            direct_channels.append(
                Channel(source_qm=hub_qm, target_qm=target_qm, demand=demand, hops=1, path=[hub_qm, target_qm])
            )
            added_pairs.add((hub_qm, target_qm))

    return sorted(direct_channels, key=lambda item: (item.source_qm, item.target_qm))


def build_target_rows(
    applications: Dict[str, Application],
    demands: List[DemandEdge],
    assignments: Dict[str, str],
    channels: List[Channel],
) -> List[dict]:
    _ = applications
    rows: List[dict] = []
    for edge in demands:
        producer_qm = assignments[edge.producer_app_id]
        consumer_qm = assignments[edge.consumer_app_id]
        remote_queue_name = f"RQ.{edge.consumer_app_id}.{canonical_token(edge.queue_name, 'queue')}"
        local_queue_name = f"LQ.{edge.consumer_app_id}.{canonical_token(edge.queue_name, 'queue')}"
        same_qm = producer_qm == consumer_qm
        xmit_q_name = "" if same_qm else f"XMIT.{producer_qm}.{consumer_qm}"
        rows.append(
            {
                "producer_app_id": edge.producer_app_id,
                "consumer_app_id": edge.consumer_app_id,
                "queue_name": edge.queue_name,
                "producer_qm": producer_qm,
                "consumer_qm": consumer_qm,
                "producer_remote_q": remote_queue_name,
                "consumer_local_q": local_queue_name,
                "xmit_q_name": xmit_q_name,
                "channel_sender": "" if same_qm else f"{producer_qm}.{consumer_qm}",
                "channel_receiver": "" if same_qm else f"{consumer_qm}.{producer_qm}",
                "flow_weight": f"{edge.weight:.1f}",
            }
        )

    for channel in channels:
        rows.append(
            {
                "producer_app_id": "",
                "consumer_app_id": "",
                "queue_name": "",
                "producer_qm": channel.source_qm,
                "consumer_qm": channel.target_qm,
                "producer_remote_q": "",
                "consumer_local_q": "",
                "xmit_q_name": f"XMIT.{channel.source_qm}.{channel.target_qm}",
                "channel_sender": f"{channel.source_qm}.{channel.target_qm}",
                "channel_receiver": f"{channel.target_qm}.{channel.source_qm}",
                "flow_weight": f"{channel.demand:.1f}",
            }
        )
    return rows
