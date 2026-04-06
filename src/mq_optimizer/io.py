from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, List

from .models import FlowRecord


def _pick(row: dict, *keys: str) -> str:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return str(row[key]).strip()
    return ""


def load_flow_records(csv_path: Path) -> List[FlowRecord]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for row in reader:
            rows.append(
                FlowRecord(
                    queue_name=_pick(row, "Discrete Queue Name"),
                    producer_name=_pick(row, "ProducerName"),
                    consumer_name=_pick(row, "ConsumerName"),
                    primary_app_name=_pick(row, "Primary App Full Name"),
                    primary_app_display=_pick(row, "PrimaryAppDisp"),
                    primary_app_role=_pick(row, "PrimaryAppRole"),
                    queue_manager_name=_pick(row, "queue_manager_name"),
                    app_id=_pick(row, "app_id"),
                    neighborhood=_pick(row, "Primary Neighborhood", "Neighborhood"),
                    line_of_business=_pick(row, "line_of_business"),
                    data_classification=_pick(row, "Primary Data Classification"),
                    pci=_pick(row, "PCI"),
                    critical_payment_app=_pick(row, "Enterprise Critical Payment App"),
                    remote_q_mgr_name=_pick(row, "remote_q_mgr_name"),
                    remote_q_name=_pick(row, "remote_q_name"),
                    xmit_q_name=_pick(row, "xmit_q_name"),
                    raw={str(k): str(v).strip() for k, v in row.items()},
                )
            )
        return rows


def write_csv(path: Path, rows: Iterable[dict], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

