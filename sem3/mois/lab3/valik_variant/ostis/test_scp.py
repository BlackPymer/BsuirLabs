"""Запуск и проверка SCP-программ и sc-агента в sc-machine.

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
    result = found[0].get("_result")
    template = ScTemplate()
    template.triple(
        result, sc_type.VAR_PERM_POS_ARC, (sc_type.UNKNOWN, "_element")
    )
    return [
        item.get("_element")
        for item in client.search_by_template(template)
    ]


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
    template = ScTemplate()
    template.triple(
        result, sc_type.VAR_PERM_POS_ARC, (sc_type.UNKNOWN, "_element")
    )
    return result, [
        item.get("_element")
        for item in client.search_by_template(template)
    ]


def run_scp_tests() -> list[dict]:
    tests = [
        {
            "id": "SCP-1",
            "description": "IT + ML-разработчик: непустой результат",
            "program": "test_program_for_searching_it_ml_executors",
            "marker": "test_result_it_ml_executors",
        },
        {
            "id": "SCP-2",
            "description": "IT + QA-инженер: кандидат исключён по руководителю",
            "program": "test_program_for_searching_it_qa_executors",
            "marker": "test_result_it_qa_executors",
        },
        {
            "id": "SCP-3",
            "description": "Некорректный аргумент: организация вместо подразделения",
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
            "description": "IT + ML-разработчик",
            "department": "department_it",
            "position": "position_ml_developer",
        },
        {
            "id": "SCP-AGENT-2",
            "description": "IT + QA-инженер: пустой результат после доп. условия",
            "department": "department_it",
            "position": "position_qa",
        },
        {
            "id": "SCP-AGENT-3",
            "description": "Некорректный класс подразделения",
            "department": "organization_it_soft",
            "position": "position_ml_developer",
        },
        {
            "id": "SCP-AGENT-4",
            "description": "Отсутствует обязательный аргумент position",
            "department": "department_it",
            "position": None,
        },
        {
            "id": "SCP-AGENT-5",
            "description": "Корректные аргументы, подходящих сотрудников нет",
            "department": "department_hr",
            "position": "position_qa",
        },
    ]
    records = []
    for scenario in scenarios:
        args = [K[scenario["department"]]]
        if scenario["position"] is not None:
            args.append(K[scenario["position"]])
        action = make_action("action_search_department_executors", args)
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

    # Повторный запрос с теми же аргументами без изменения исходных данных.
    repeat_results = []
    for _ in range(2):
        action = make_action(
            "action_search_department_executors",
            [K["department_it"], K["position_ml_developer"]],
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
    """Прямой поиск по структуре sc-шаблонов 2/5/3 (без SCP-программы).

    Используются те же классы и отношения, что в
    @search_department_employees_template,
    @search_staff_employee_by_department_and_position_template и
    @search_department_head_with_position_template.
    """
    department = K["department_it"]
    position = K["position_ml_developer"]

    template = ScTemplate()
    template.triple(
        K["concept_staff_employee"],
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
        K["nrel_holds_position"],
    )
    employees = [
        idtf(item.get("_employee"))
        for item in client.search_by_template(template)
    ]

    template = ScTemplate()
    template.quintuple(
        (sc_type.VAR_NODE, "_head"),
        sc_type.VAR_COMMON_ARC,
        department,
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_is_head_of"],
    )
    heads = [
        idtf(item.get("_head"))
        for item in client.search_by_template(template)
    ]
    return {
        "department": "department_it",
        "position": "position_ml_developer",
        "employees": sorted(employees),
        "heads": sorted(heads),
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
                + "; heads="
                + ", ".join(output["template_search"]["heads"])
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
