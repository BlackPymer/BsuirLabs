"""Контрольное отдельное выполнение Q1/Q2 вне SPADE.

Запуск:
    ../../spade/.venv/bin/python execute_queries.py

Результат сохраняется в ../results/sparql_control.txt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
sys.path.insert(0, str(PROJECT_DIR / "spade"))

from rdflib import Graph  # noqa: E402
from queries import process_request  # noqa: E402

SCENARIOS = [
    ("department_it", "position_ml_developer"),
    ("department_hr", "position_qa"),
    ("department_it", "position_qa"),
    ("department_hr", "position_hr_manager"),
    ("organization_it_soft", "position_ml_developer"),
    ("department_it", "position_ceo"),
]

def main() -> int:
    graph = Graph()
    graph.parse(PROJECT_DIR / "rdf" / "personnel_management.rdf", format="xml")
    lines = [f"RDF triples: {len(graph)}", ""]
    for department, position in SCENARIOS:
        result = process_request(
            graph, {"department": department, "position": position}
        )
        lines.append(f"=== {department} + {position} ===")
        lines.append(
            json.dumps(result.as_dict(), ensure_ascii=False, indent=2)
        )
        lines.append("")
    text = "\n".join(lines)
    (PROJECT_DIR / "results" / "sparql_control.txt").write_text(
        text, encoding="utf-8"
    )
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
