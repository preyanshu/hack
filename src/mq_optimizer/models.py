from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class FlowRecord:
    queue_name: str
    producer_name: str
    consumer_name: str
    primary_app_name: str
    primary_app_display: str
    primary_app_role: str
    queue_manager_name: str
    app_id: str
    neighborhood: str
    line_of_business: str
    data_classification: str
    pci: str
    critical_payment_app: str
    remote_q_mgr_name: str
    remote_q_name: str
    xmit_q_name: str
    raw: Dict[str, str] = field(default_factory=dict)


@dataclass
class Application:
    app_id: str
    app_name: str
    display_name: str
    neighborhoods: Dict[str, int] = field(default_factory=dict)
    line_of_businesses: Dict[str, int] = field(default_factory=dict)
    classifications: Dict[str, int] = field(default_factory=dict)
    pci_flags: Dict[str, int] = field(default_factory=dict)
    producer_count: int = 0
    consumer_count: int = 0
    observed_qms: Dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class DemandEdge:
    producer_app_id: str
    consumer_app_id: str
    queue_name: str
    weight: float


@dataclass
class AssignmentDecision:
    app_id: str
    app_name: str
    assigned_qm: str
    score: float
    alternatives: Dict[str, float]
    score_breakdown: Dict[str, Dict[str, float]]
    rationale: List[str]


@dataclass(frozen=True)
class Channel:
    source_qm: str
    target_qm: str
    demand: float
    hops: int = 1
    path: List[str] = field(default_factory=list)


@dataclass
class ComplexityReport:
    layer: str
    app_count: int
    qm_count: int
    demand_edges: int
    channel_edges: int
    graph_density: float
    avg_hops: float
    max_fan_out: int
    ownership_fragmentation: int
    security_crossings: int
    cycle_edges: int
    isolated_apps: int
    composite_score: float


@dataclass(frozen=True)
class LLMEnrichment:
    app_id: str
    canonical_app_name: str
    canonical_business_domain: str
    inferred_role: str
    inferred_neighborhood: str
    inferred_risk_level: str
    confidence: float
    reasoning: List[str]
    suggested_qm_hint: Optional[str] = None
