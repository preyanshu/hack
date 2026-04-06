from __future__ import annotations

from typing import Dict, List

from .models import Channel


def build_dot(assignments: Dict[str, str], channels: List[Channel]) -> str:
    lines = [
        "digraph mq_target {",
        "  rankdir=LR;",
        "  node [shape=box, style=rounded];",
    ]
    for app_id, qm in sorted(assignments.items()):
        lines.append(f'  "{app_id}" -> "{qm}" [label="owned_by"];')
    for channel in channels:
        lines.append(
            f'  "{channel.source_qm}" -> "{channel.target_qm}" '
            f'[label="demand={channel.demand:.1f},hops={channel.hops}"];'
        )
    lines.append("}")
    return "\n".join(lines) + "\n"
