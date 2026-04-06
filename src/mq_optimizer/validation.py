from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Tuple

from .models import FlowRecord
from .normalize import canonical_token, normalize_text


REQUIRED_COLUMNS = [
    "Discrete Queue Name",
    "PrimaryAppRole",
]


def validate_records(records: List[FlowRecord]) -> Dict[str, object]:
    missing_fields = Counter()
    contradictions: List[dict] = []
    warnings: List[str] = []

    app_roles: Dict[str, set[str]] = defaultdict(set)
    app_neighborhoods: Dict[str, set[str]] = defaultdict(set)
    app_classifications: Dict[str, set[str]] = defaultdict(set)

    for row_number, record in enumerate(records, start=2):
        app_id = record.app_id or canonical_token(record.primary_app_display or record.primary_app_name, "unknown_app")
        if not (record.queue_name or record.remote_q_name):
            missing_fields["queue_name_or_remote_q_name"] += 1
        if not app_id:
            missing_fields["app_id"] += 1
        if not record.primary_app_role:
            missing_fields["PrimaryAppRole"] += 1
        if not record.queue_manager_name:
            missing_fields["queue_manager_name"] += 1

        role = normalize_text(record.primary_app_role)
        if role:
            app_roles[app_id].add(role)
        if record.neighborhood:
            app_neighborhoods[app_id].add(record.neighborhood)
        if record.data_classification:
            app_classifications[app_id].add(record.data_classification)

        if role == "unknown":
            warnings.append(f"Row {row_number}: unrecognized application role for app {app_id}.")

    for app_id, roles in sorted(app_roles.items()):
        canonical_roles = {role for role in roles if role}
        producer_like = any("producer" in role for role in canonical_roles)
        consumer_like = any("consumer" in role for role in canonical_roles)
        non_standard = [role for role in sorted(canonical_roles) if "producer" not in role and "consumer" not in role]
        if non_standard:
            contradictions.append(
                {
                    "app_id": app_id,
                    "issue": "non_standard_roles",
                    "details": non_standard,
                    "severity": "medium",
                }
            )
        if len(app_neighborhoods.get(app_id, set())) > 1:
            contradictions.append(
                {
                    "app_id": app_id,
                    "issue": "multiple_neighborhoods",
                    "details": sorted(app_neighborhoods[app_id]),
                    "severity": "low",
                }
            )
        if len(app_classifications.get(app_id, set())) > 1:
            contradictions.append(
                {
                    "app_id": app_id,
                    "issue": "multiple_classifications",
                    "details": sorted(app_classifications[app_id]),
                    "severity": "medium",
                }
            )
        if producer_like and consumer_like:
            warnings.append(f"App {app_id} acts as both producer and consumer; treated as bi-directional.")

    severe_count = sum(1 for item in contradictions if item["severity"] == "high")
    confidence = max(0.0, 1.0 - 0.03 * len(contradictions) - 0.02 * sum(missing_fields.values()))
    return {
        "required_columns": REQUIRED_COLUMNS,
        "record_count": len(records),
        "missing_field_counts": dict(sorted(missing_fields.items())),
        "contradictions": contradictions,
        "warnings": warnings,
        "input_quality_score": round(confidence, 4),
        "severe_issue_count": severe_count,
        "safe_to_optimize": severe_count == 0,
    }

