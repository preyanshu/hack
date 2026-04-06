from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

from .models import Application, LLMEnrichment


def _dominant(counter_map: Dict[str, int], default: str = "Unknown") -> str:
    if not counter_map:
        return default
    return max(counter_map.items(), key=lambda item: item[1])[0]


def candidate_penalties(
    app: Application,
    qm: str,
    enrichments: Dict[str, LLMEnrichment],
    qm_loads: Dict[str, int],
    qm_metadata: Dict[str, dict],
) -> Tuple[bool, Dict[str, float], List[str]]:
    enrichment = enrichments.get(app.app_id)
    dominant_neighborhood = _dominant(app.neighborhoods)
    dominant_domain = _dominant(app.line_of_businesses)
    pci_yes = any(flag.lower() == "yes" for flag in app.pci_flags)
    critical = enrichment.inferred_risk_level in {"high", "critical"} if enrichment else False

    meta = qm_metadata.get(qm, {})
    hard_allowed = True
    rationale: List[str] = []
    penalties: Dict[str, float] = {
        "reuse_bonus": -5.0 if qm in app.observed_qms else 0.0,
        "capacity_penalty": max(qm_loads.get(qm, 0) - 3, 0) * 3.0,
        "neighborhood_penalty": 0.0,
        "domain_penalty": 0.0,
        "security_penalty": 0.0,
        "risk_penalty": 0.0,
        "llm_hint_bonus": 0.0,
        "dispersion_penalty": max(len(app.observed_qms) - 1, 0) * 1.5,
    }

    if dominant_neighborhood != "Unknown" and meta.get("neighborhood") not in (None, dominant_neighborhood):
        penalties["neighborhood_penalty"] = 2.5
        rationale.append(f"QM neighborhood mismatch: expected {dominant_neighborhood}, found {meta.get('neighborhood', 'unknown')}.")
    if dominant_domain != "Unknown" and meta.get("domain") not in (None, dominant_domain):
        penalties["domain_penalty"] = 2.0
        rationale.append(f"QM domain mismatch: expected {dominant_domain}, found {meta.get('domain', 'unknown')}.")
    if pci_yes and not meta.get("pci_capable", True):
        hard_allowed = False
        rationale.append("Rejected because PCI-like application cannot be assigned to a non-PCI-capable QM.")
    elif pci_yes:
        penalties["security_penalty"] = 0.0
    else:
        penalties["security_penalty"] = 1.0 if meta.get("pci_capable", False) else 0.0

    if critical and meta.get("shared_low_trust", False):
        hard_allowed = False
        rationale.append("Rejected because critical/high-risk application cannot be assigned to a low-trust shared QM.")
    if critical and qm_loads.get(qm, 0) >= 4:
        penalties["risk_penalty"] = 3.5
        rationale.append("Critical application receives extra penalty on an already busy QM.")

    if enrichment and enrichment.suggested_qm_hint == qm and enrichment.confidence >= 0.8:
        penalties["llm_hint_bonus"] = -1.5
        rationale.append("Applied soft LLM queue-manager hint bonus.")

    return hard_allowed, penalties, rationale


def build_qm_metadata(applications: Dict[str, Application], enrichments: Dict[str, LLMEnrichment]) -> Dict[str, dict]:
    metadata: Dict[str, dict] = defaultdict(dict)
    for app_id, app in applications.items():
        enrichment = enrichments.get(app_id)
        neighborhood = _dominant(app.neighborhoods)
        domain = _dominant(app.line_of_businesses)
        pci_capable = any(flag.lower() == "yes" for flag in app.pci_flags)
        for qm in app.observed_qms:
            metadata[qm] = {
                "neighborhood": neighborhood,
                "domain": domain,
                "pci_capable": pci_capable,
                "shared_low_trust": enrichment.inferred_risk_level == "low" if enrichment else False,
            }
    return metadata


def evaluate_assignment_policies(
    applications: Dict[str, Application],
    assignments: Dict[str, str],
    enrichments: Dict[str, LLMEnrichment],
) -> Dict[str, object]:
    by_qm: Dict[str, List[str]] = defaultdict(list)
    violations: List[dict] = []
    warnings: List[str] = []

    for app_id, qm in assignments.items():
        by_qm[qm].append(app_id)

    for qm, app_ids in sorted(by_qm.items()):
        pci_apps = [app_id for app_id in app_ids if any(flag.lower() == "yes" for flag in applications[app_id].pci_flags)]
        non_pci_apps = [app_id for app_id in app_ids if not any(flag.lower() == "yes" for flag in applications[app_id].pci_flags)]
        if pci_apps and non_pci_apps:
            violations.append(
                {
                    "qm": qm,
                    "issue": "mixed_pci_and_non_pci",
                    "severity": "high",
                    "apps": sorted(app_ids),
                }
            )
        if len(app_ids) > 5:
            warnings.append(f"QM {qm} has high ownership concentration with {len(app_ids)} applications.")
        domains = {enrichments[app_id].canonical_business_domain for app_id in app_ids if app_id in enrichments}
        if len(domains) > 2:
            warnings.append(f"QM {qm} spans many business domains: {sorted(domains)}.")

    return {
        "violations": violations,
        "warnings": warnings,
        "safe_to_provision": not any(item["severity"] == "high" for item in violations),
    }
