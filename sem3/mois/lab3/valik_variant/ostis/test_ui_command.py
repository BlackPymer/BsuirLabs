"""Проверка пользовательских команд OSTIS для ЛР3.

Для каждой команды проверяется:
- подключение к ui_user_command_class_atom / ui_user_command_class_view_kb;
- наличие шаблона ui_nrel_command_template;
- выполнение действия, построенного по этому шаблону (rrel_1/rrel_2),
  так же, как это делает интерфейс sc-web.

Команды:
- ui_menu_for_searching_department_executors     -> SCP-реализация;
- ui_menu_for_searching_department_executors_cpp -> C++-реализация.
"""

from __future__ import annotations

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


def has_class(entity, class_idtf) -> bool:
    template = ScTemplate()
    template.triple(K[class_idtf], sc_type.VAR_PERM_POS_ARC, entity)
    return bool(client.search_by_template(template))


def command_template(command_idtf: str) -> tuple[dict, list[str]]:
    command = K[command_idtf]
    info = {
        "command_idtf": command_idtf,
        "command": idtf(command),
        "is_atom_command": has_class(command, "ui_user_command_class_atom"),
        "is_view_kb_command": has_class(
            command, "ui_user_command_class_view_kb"
        ),
    }
    template = ScTemplate()
    template.quintuple(
        command,
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE_STRUCTURE, "_template"),
        sc_type.VAR_PERM_POS_ARC,
        K["ui_nrel_command_template"],
    )
    found = client.search_by_template(template)
    members: list[str] = []
    if found:
        structure = found[0].get("_template")
        template = ScTemplate()
        template.triple(
            structure,
            sc_type.VAR_PERM_POS_ARC,
            (sc_type.UNKNOWN, "_member"),
        )
        members = [
            idtf(item.get("_member"))
            for item in client.search_by_template(template)
        ]
    return info, members


def run_ui_action(
    action_class_idtf: str, department_idtf: str, position_idtf: str
) -> dict:
    constr = ScConstruction()
    constr.generate_node(sc_type.CONST_NODE, "action")
    constr.generate_connector(
        sc_type.CONST_PERM_POS_ARC, K[action_class_idtf], "action"
    )
    for index, arg in enumerate(
        (K[department_idtf], K[position_idtf]), start=1
    ):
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

    deadline = time.time() + 15
    status = "timeout"
    while time.time() < deadline:
        for candidate in (
            "action_finished_successfully",
            "action_finished_unsuccessfully",
            "action_finished_with_error",
        ):
            template = ScTemplate()
            template.triple(
                K[candidate], sc_type.VAR_PERM_POS_ARC, action
            )
            if client.search_by_template(template):
                status = candidate
                break
        if status != "timeout":
            break
        time.sleep(0.05)

    template = ScTemplate()
    template.quintuple(
        action,
        sc_type.VAR_COMMON_ARC,
        (sc_type.VAR_NODE_STRUCTURE, "_result"),
        sc_type.VAR_PERM_POS_ARC,
        K["nrel_result"],
    )
    found = client.search_by_template(template)
    members = []
    if found:
        structure = found[0].get("_result")
        template = ScTemplate()
        template.triple(
            structure,
            sc_type.VAR_PERM_POS_ARC,
            (sc_type.UNKNOWN, "_member"),
        )
        members = [
            idtf(item.get("_member"))
            for item in client.search_by_template(template)
            if client.get_elements_types(item.get("_member"))[0].is_node()
        ]

    return {
        "action_class": action_class_idtf,
        "department": department_idtf,
        "position": position_idtf,
        "status": status,
        "members": members,
    }


def main() -> int:
    client.connect(URL)
    try:
        commands = [
            (
                "ui_menu_for_searching_department_executors",
                "action_search_department_executors",
            ),
            (
                "ui_menu_for_searching_department_executors_cpp",
                "action_search_department_executors_cpp",
            ),
        ]
        output = {"commands": [], "scenarios": []}
        for command_idtf, action_class in commands:
            info, members = command_template(command_idtf)
            output["commands"].append(
                {"info": info, "template_members": members}
            )
            output["scenarios"].append(
                run_ui_action(
                    action_class, "department_it", "position_ml_developer"
                )
            )
            output["scenarios"].append(
                run_ui_action(action_class, "department_it", "position_qa")
            )
        (RESULTS_DIR / "ui_command.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(json.dumps(output, ensure_ascii=False, indent=2))
    finally:
        client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
