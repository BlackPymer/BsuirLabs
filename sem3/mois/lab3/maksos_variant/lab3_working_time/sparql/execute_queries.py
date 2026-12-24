"""Контрольное выполнение SPARQL-запроса вне SPADE для предметной области
«Учёт рабочего времени».

Запуск (из окружения SPADE):
    ../spade/.venv/bin/python execute_queries.py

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
from semantic_spade_agents import process_request  # noqa: E402

SCENARIOS = [
    ("Отдел_Разработки", "Программист"),
    ("Отдел_Разработки", "Тестировщик"),
    ("График_5_2", "Программист"),
    ("Отдел_Разработки", "Несуществующая_Должность"),
]


def main() -> int:
    graph = Graph()
    graph.parse(PROJECT_DIR / "rdf" / "working_time.rdf", format="xml")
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
    results_dir = PROJECT_DIR / "results"
    results_dir.mkdir(exist_ok=True)
    (results_dir / "sparql_control.txt").write_text(
        text, encoding="utf-8"
    )
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())