"""Запуск и проверка SCP-программ и sc-агента в sc-machine (Учёт рабочего времени).

Пример:
    python test_scp.py --scp
    python test_scp.py --agent
    python test_scp.py --all

Требуется запущенная sc-machine с базой знаний ЛР3 на ws://localhost:8090/ws.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from sc_client import client
from sc_client.constants import sc_type
from sc_client.models import ScConstruction, ScTemplate
from sc_client.sc_keynodes import ScKeynodes

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR.parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)
URL = "ws://localhost:8090/ws"

K = ScKeynodes()


def idtf(addr) -> str:
    template = ScTemplate()
    template.quintuple(
        addr,
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE_LINK, "_idtf"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_main_idtf"],
    )
    found = client.search_by_template(template)
    if not found:
        return str(addr)
    return client.get_link_content(found[0].get("_idtf"))[0].data


def wait_finished(action, timeout: float = 20.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        for status in (
            "action_finished_successfully",
            "action_finished_unsuccessfully",
            "action_finished_with_error",
        ):
            template = ScTemplate()
            template.triple(K[status], sc_type.VAR_PERM_POS_ARC, action)
            if client.search_by_template(template):
                return status
        time.sleep(0.05)
    return "timeout"


def make_action(class_idtf: str, args: list) -> object:
    constr = ScConstruction()
    constr.generate_node(sc_type.CONST_NODE, "action")
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K[class_idtf], "action"
    )
    for index, arg in enumerate(args, start=1):
        constr.generate_connector(
            sc_type.CONST_PERM_POS_ARC, "action", arg, f"arg_arc_{index}"
        )
        constr.generate_connector(
            sc_type.CONST_PERM_POS_ARC, K[f"rrel_{index}"], f"arg_arc_{index}"
        )
    action = client.create_elements(constr)[0]

    constr = ScConstruction()
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K["action_initiated"], action
    )
    client.create_elements(constr)
    return action


def make_scp_interpretation_action(program_addr):
    constr = ScConstruction()
    constr.generate_node(sc_type.CONST_NODE, "action")
    constr.generate_node(sc_type.CONST_NODE_STRUCTURE, "params")
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC,
        K["action_scp_interpretation_request"],
        "action",
    )
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, "action", program_addr, "arg1"
    )
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K["rrel_1"], "arg1"
    )
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, "action", "params", "arg2"
    )
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K["rrel_2"], "arg2"
    )
    action = client.create_elements(constr)[0]

    constr = ScConstruction()
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K["action_initiated"], action
    )
    client.create_elements(constr)
    return action


def clear_marker(marker_addr) -> None:
    template = ScTemplate()
    template.quintuple(
        marker_addr,
        (sc_type.VAR_COMMON_ARC, "_arc"),
        (sc_type.VAR_NODE_STRUCTURE, "_result"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_result"],
    )
    for item in client.search_by_template(template):
        client.delete_elements(item.get("_arc"), item.get("_result"))


def structure_nodes(result) -> list:
    """Вернуть только sc-узлы структуры (без дуг и коннекторов)."""
    template = ScTemplate()
    template.triple(
        result, sc_type.VAR_PERM_POS_ARC, (sc_type.UNKNOWN, "_element")
    )
    return [
        item.get("_element")
        for item in client.search_by_template(template)
        if client.get_elements_types(item.get("_element"))[0].is_node()
    ]


def get_result_of_action(action_addr):
    template = ScTemplate()
    template.quintuple(
        action_addr,
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE_STRUCTURE, "_result"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_result"],
    )
    found = client.search_by_template(template)
    if not found:
        return []
    return structure_nodes(found[0].get("_result"))


def get_result_of_marker(marker_addr):
    template = ScTemplate()
    template.quintuple(
        marker_addr,
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE_STRUCTURE, "_result"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_result"],
    )
    found = client.search_by_template(template)
    if not found:
        return None, []
    result = found[0].get("_result")
    return result, structure_nodes(result)


def run_scp_tests() -> list[dict]:
    tests = [
        {
            "id": "SCP-1",
            "description": "Отдел разработки + Программист (непустой результат)",
            "program": "test_program_for_searching_dev_programmers",
            "marker": "test_result_dev_programmers",
        },
        {
            "id": "SCP-2",
            "description": "Отдел разработки + Тестировщик (пустой результат)",
            "program": "test_program_for_searching_testers",
            "marker": "test_result_testers",
        },
        {
            "id": "SCP-3",
            "description": "Некорректный аргумент: не отдел вместо концепта отдела",
            "program": "test_program_for_searching_with_incorrect_argument",
            "marker": "test_result_incorrect_argument",
        },
    ]

    records = []
    for test in tests:
        marker = K[test["marker"]]
        clear_marker(marker)
        action = make_scp_interpretation_action(K[test["program"]])
        status = wait_finished(action)
        result, members = get_result_of_marker(marker)
        record = {
            "id": test["id"],
            "description": test["description"],
            "program": test["program"],
            "action": str(action),
            "status": status,
            "result": str(result) if result else None,
            "members": [
                {"addr": str(member), "idtf": idtf(member)}
                for member in members
            ],
        }
        records.append(record)
        print(
            f"{test['id']}: {status}; members="
            + ", ".join(item["idtf"] for item in record["members"])
        )
    return records


def run_agent_tests() -> list[dict]:
    scenarios = [
        {
            "id": "SCP-AGENT-1",
            "description": "Отдел разработки + Программист (непустой результат)",
            "department": "otdel_razrabotki",
            "position": "programmist",
        },
        {
            "id": "SCP-AGENT-2",
            "description": "Отдел разработки + Тестировщик (пустой результат)",
            "department": "otdel_razrabotki",
            "position": "tester",
        },
        {
            "id": "SCP-AGENT-3",
            "description": "Некорректный класс первого аргумента",
            "department": "grafik_5_2",
            "position": "programmist",
        },
        {
            "id": "SCP-AGENT-4",
            "description": "Отсутствует обязательный аргумент position",
            "department": "otdel_razrabotki",
            "position": None,
        },
        {
            "id": "SCP-AGENT-5",
            "description": "Некорректный класс второго аргумента (график вместо должности)",
            "department": "otdel_razrabotki",
            "position": "grafik_5_2",
        },
    ]
    records = []
    for scenario in scenarios:
        args = [K[scenario["department"]]]
        if scenario["position"] is not None:
            args.append(K[scenario["position"]])
        action = make_action("action_search_working_time_records", args)
        status = wait_finished(action)
        members = get_result_of_action(action)
        record = {
            **scenario,
            "action": str(action),
            "status": status,
            "members": [
                {"addr": str(member), "idtf": idtf(member)}
                for member in members
            ],
        }
        records.append(record)
        print(
            f"{scenario['id']}: {status}; members="
            + ", ".join(item["idtf"] for item in record["members"])
        )

    repeat_results = []
    for _ in range(2):
        action = make_action(
            "action_search_working_time_records",
            [K["otdel_razrabotki"], K["programmist"]],
        )
        status = wait_finished(action)
        members = get_result_of_action(action)
        repeat_results.append(
            {
                "action": str(action),
                "status": status,
                "members": sorted(idtf(member) for member in members),
            }
        )
    records.append(
        {
            "id": "SCP-AGENT-6",
            "description": "Повторный запрос с теми же аргументами",
            "runs": repeat_results,
            "same_result": repeat_results[0]["members"]
            == repeat_results[1]["members"],
        }
    )
    print(
        "SCP-AGENT-6: same_result="
        f"{records[-1]['same_result']}; "
        + ", ".join(repeat_results[0]["members"])
    )
    return records


def run_template_search() -> dict:
    """Прямой поиск по структуре sc-шаблонов для учёта рабочего времени."""
    department = K["otdel_razrabotki"]
    position = K["programmist"]

    template = ScTemplate()
    template.triple(
        K["concept_employee"],
        sc_type.VAR_PERM_POS_ARC,
        (sc_type.VAR_NODE, "_employee"),
    )
    template.quintuple(
        "_employee",
        sc_type.VAR_COMMON_ARC,
        department,
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_works_in"],
    )
    template.quintuple(
        "_employee",
        sc_type.VAR_COMMON_ARC,
        position,
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_has_position"],
    )
    template.quintuple(
        "_employee",
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE, "_schedule"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_has_schedule"],
    )
    employees = [
        idtf(item.get("_employee"))
        for item in client.search_by_template(template)
    ]

    template = ScTemplate()
    template.quintuple(
        (sc_type.VAR_NODE, "_day"),
        sc_type.VAR_COMMON_ARC,
        K["tabel_mart_2024"],
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_relates_to_timesheet"],
    )
    days = [
        idtf(item.get("_day"))
        for item in client.search_by_template(template)
    ]
    return {
        "department": "otdel_razrabotki",
        "position": "programmist",
        "employees": sorted(employees),
        "days": sorted(days),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scp", action="store_true", help="SCP-программы")
    parser.add_argument("--agent", action="store_true", help="sc-агент")
    parser.add_argument("--all", action="store_true", help="всё")
    args = parser.parse_args()
    if not (args.scp or args.agent or args.all):
        args.all = True

    client.connect(URL)
    output = {"url": URL, "scp": [], "agent": []}
    try:
        if args.scp or args.all:
            output["scp"] = run_scp_tests()
        if args.agent or args.all:
            output["agent"] = run_agent_tests()
        if args.all:
            output["template_search"] = run_template_search()
            print(
                "TEMPLATE-SEARCH: employees="
                + ", ".join(output["template_search"]["employees"])
                + "; days="
                + ", ".join(output["template_search"]["days"])
            )
    finally:
        (RESULTS_DIR / "scp_tests.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
