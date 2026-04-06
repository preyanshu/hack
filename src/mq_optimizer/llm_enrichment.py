from __future__ import annotations

import json
from dataclasses import asdict
from typing import Dict, List

from .models import Application, FlowRecord, LLMEnrichment
from .normalize import normalize_text


SYSTEM_PROMPT = """You are an enterprise IBM MQ topology analysis assistant.

Your job is to normalize messy inventory metadata into structured JSON that can be consumed by a deterministic optimization engine.

You must:
- preserve uncertainty explicitly
- never invent infrastructure that is not supported by the input
- produce JSON only
- keep reasoning concise and operational

You are not allowed to assign the final topology. You only enrich metadata for the optimizer.
"""


USER_PROMPT_TEMPLATE = """You are given IBM MQ inventory evidence for a single application.

Task:
Infer canonical metadata for the application and return a JSON object with exactly this schema:

{{
  "app_id": "string",
  "canonical_app_name": "string",
  "canonical_business_domain": "string",
  "inferred_role": "producer|consumer|producer_consumer|unknown",
  "inferred_neighborhood": "string",
  "inferred_risk_level": "low|medium|high|critical",
  "confidence": 0.0,
  "reasoning": ["short bullet 1", "short bullet 2"],
  "suggested_qm_hint": "string or empty"
}}

Rules:
- Use only evidence in the input.
- If fields are noisy, normalize them to enterprise-friendly labels.
- If confidence is low, say so in reasoning.
- `suggested_qm_hint` is optional guidance only, not a hard assignment.
- Return JSON only. No markdown.

Application evidence:
{application_payload}
"""


def build_application_payload(app: Application) -> Dict[str, object]:
    return {
        "app_id": app.app_id,
        "app_name": app.app_name,
        "display_name": app.display_name,
        "observed_qms": dict(sorted(app.observed_qms.items())),
        "neighborhoods": dict(sorted(app.neighborhoods.items())),
        "line_of_businesses": dict(sorted(app.line_of_businesses.items())),
        "classifications": dict(sorted(app.classifications.items())),
        "pci_flags": dict(sorted(app.pci_flags.items())),
        "producer_count": app.producer_count,
        "consumer_count": app.consumer_count,
    }


def build_prompt_bundle(app: Application) -> Dict[str, str]:
    payload = json.dumps(build_application_payload(app), indent=2, sort_keys=True)
    return {
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": USER_PROMPT_TEMPLATE.format(application_payload=payload),
    }


def _infer_role(app: Application) -> str:
    has_producer = app.producer_count > 0
    has_consumer = app.consumer_count > 0
    if has_producer and has_consumer:
        return "producer_consumer"
    if has_producer:
        return "producer"
    if has_consumer:
        return "consumer"
    return "unknown"


def _infer_risk(app: Application) -> str:
    classification_blob = " ".join(app.classifications.keys()).lower()
    pci_blob = " ".join(app.pci_flags.keys()).lower()
    if "yes" in pci_blob or "highly confidential" in classification_blob:
        return "critical"
    if "confidential" in classification_blob:
        return "high"
    if classification_blob:
        return "medium"
    return "low"


def _canonical_domain(app: Application) -> str:
    if app.line_of_businesses:
        return max(app.line_of_businesses.items(), key=lambda item: item[1])[0]
    normalized = normalize_text(app.display_name or app.app_name)
    if "payment" in normalized or "card" in normalized:
        return "Payments"
    if "loan" in normalized or "lending" in normalized:
        return "Consumer Lending"
    return "Unknown"


def _canonical_name(app: Application) -> str:
    base = app.display_name or app.app_name or app.app_id
    return " ".join(word.capitalize() for word in normalize_text(base).split()) or app.app_id


def mock_llm_enrich_application(app: Application) -> LLMEnrichment:
    role = _infer_role(app)
    neighborhood = max(app.neighborhoods.items(), key=lambda item: item[1])[0] if app.neighborhoods else "Unknown"
    risk = _infer_risk(app)
    domain = _canonical_domain(app)
    canonical_name = _canonical_name(app)
    suggested_qm_hint = max(app.observed_qms.items(), key=lambda item: item[1])[0] if app.observed_qms else ""
    confidence = 0.92 if app.observed_qms and app.neighborhoods else 0.68

    reasoning = [
        f"Observed producer_count={app.producer_count} and consumer_count={app.consumer_count}, so inferred role is {role}.",
        f"Dominant business context is {domain}; dominant neighborhood is {neighborhood}.",
    ]
    if suggested_qm_hint:
        reasoning.append(f"Most frequently observed queue manager is {suggested_qm_hint}, used only as a soft hint.")
    else:
        reasoning.append("No observed queue manager was present, so no queue manager hint was emitted.")

    return LLMEnrichment(
        app_id=app.app_id,
        canonical_app_name=canonical_name,
        canonical_business_domain=domain,
        inferred_role=role,
        inferred_neighborhood=neighborhood,
        inferred_risk_level=risk,
        confidence=confidence,
        reasoning=reasoning,
        suggested_qm_hint=suggested_qm_hint or None,
    )


def run_mock_llm_enrichment(applications: Dict[str, Application]) -> Dict[str, LLMEnrichment]:
    return {app_id: mock_llm_enrich_application(app) for app_id, app in applications.items()}


def serialize_enrichment_results(enrichments: Dict[str, LLMEnrichment]) -> Dict[str, object]:
    return {
        "engine": "mock_llm",
        "note": "Replace mock_llm_enrich_application with a Gemini API call later; keep the prompt and JSON contract unchanged.",
        "results": {app_id: asdict(payload) for app_id, payload in sorted(enrichments.items())},
    }


def serialize_prompt_library(applications: Dict[str, Application]) -> Dict[str, object]:
    return {
        "system_prompt": SYSTEM_PROMPT,
        "per_application_prompts": {
            app_id: build_prompt_bundle(app) for app_id, app in sorted(applications.items())
        },
    }
