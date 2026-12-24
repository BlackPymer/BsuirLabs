"""ЛР3, вариант «Учёт рабочего времени» — два агента SPADE.

Пример построен по образцу раздела 8.10 методички: один файл, агент
обработки знаний QueryAgent и агент-клиент ClientAgent, встроенный
XMPP-сервер SPADE.

Запуск:
    python semantic_spade_agents.py Отдел_Разработки Программист
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import spade
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS
from spade.agent import Agent
from spade.behaviour import CyclicBehaviour, OneShotBehaviour
from spade.message import Message
from spade.template import Template

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
ONTOLOGY_FILE = PROJECT_DIR / "rdf" / "working_time.rdf"

WT = Namespace("http://www.workingtime.com/ontologies/workingtime.owl#")
PASSWORD = os.getenv("SPADE_PASSWORD", "password")
SERVER_JID = "knowledge-server@localhost"
CLIENT_JID = "wt-client@localhost"
CLIENT_PORT = 5223
XMPP_SERVER_PORT = 5270
TIMEOUT = 10.0

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX wt:   <http://www.workingtime.com/ontologies/workingtime.owl#>
"""

# Q1. Сотрудники отдела на заданной должности.
EMPLOYEES_QUERY = PREFIXES + """
SELECT ?employee ?employeeLabel ?positionLabel
WHERE {
  ?employee rdf:type/rdfs:subClassOf* wt:Сотрудник ;
            wt:работает_в ?department ;
            wt:занимает_должность ?position .
  OPTIONAL { ?employee rdfs:label ?employeeLabel . }
  OPTIONAL { ?position rdfs:label ?positionLabel . }
}
ORDER BY ?employee
"""

# Q2. График работы конкретного сотрудника.
SCHEDULE_QUERY = PREFIXES + """
SELECT ?schedule ?scheduleLabel
WHERE {
  ?employee wt:имеет_график ?schedule .
  OPTIONAL { ?schedule rdfs:label ?scheduleLabel . }
}
ORDER BY ?schedule
"""

TYPE_QUERY = PREFIXES + """
ASK {
  ?entity rdf:type/rdfs:subClassOf* ?class .
}
"""


def setup_logging() -> None:
    logs_dir = BASE_DIR / "logs"
    logs_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        filename=str(logs_dir / "spade.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )


def local_name(term: Any) -> str:
    if isinstance(term, URIRef):
        return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]
    if isinstance(term, Literal):
        return str(term)
    return str(term)


def resolve_entity(value: str) -> URIRef:
    value = value.strip()
    if value.startswith(("http://", "https://")):
        return URIRef(value)
    return WT[value]


def is_instance(graph: Graph, entity: URIRef, class_uri: URIRef) -> bool:
    return bool(
        graph.query(
            TYPE_QUERY,
            initBindings={"entity": entity, "class": class_uri},
        ).askAnswer
    )


def exists(graph: Graph, entity: URIRef) -> bool:
    return next(graph.triples((entity, None, None)), None) is not None


@dataclass
class ProcessingResult:
    status: str
    message: str = ""
    employees: list[dict[str, str]] = field(default_factory=list)
    excluded: list[dict[str, str]] = field(default_factory=list)
    request: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "message": self.message,
            "request": self.request,
            "employees": self.employees,
            "excluded": self.excluded,
        }


def validate_arguments(
    graph: Graph, department_value: Any, position_value: Any
) -> tuple[URIRef | None, URIRef | None, ProcessingResult | None]:
    if department_value is None or position_value is None:
        missing = []
        if department_value is None:
            missing.append("department")
        if position_value is None:
            missing.append("position")
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Не заданы обязательные параметры: " + ", ".join(missing),
                request={
                    "department": "" if department_value is None else str(department_value),
                    "position": "" if position_value is None else str(position_value),
                },
            ),
        )

    if not isinstance(department_value, str) or not isinstance(position_value, str):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Параметры department и position должны быть строками",
                request={
                    "department": str(department_value),
                    "position": str(position_value),
                },
            ),
        )

    if not department_value.strip() or not position_value.strip():
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Параметры department и position не должны быть пустыми",
                request={
                    "department": department_value.strip(),
                    "position": position_value.strip(),
                },
            ),
        )

    department = resolve_entity(department_value)
    position = resolve_entity(position_value)
    request = {
        "department": local_name(department),
        "position": local_name(position),
    }

    if not exists(graph, department):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Отдел не найден: {department_value}",
            request=request,
        )
    if not is_instance(graph, department, WT.Отдел):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Аргумент не является отделом: {department_value}",
            request=request,
        )
    if not exists(graph, position):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Должность не найдена: {position_value}",
            request=request,
        )
    if not is_instance(graph, position, WT.Должность):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Аргумент не является должностью: {position_value}",
            request=request,
        )

    return department, position, None


def process_request(graph: Graph, request: dict[str, Any]) -> ProcessingResult:
    department, position, error = validate_arguments(
        graph, request.get("department"), request.get("position")
    )
    if error is not None:
        return error

    assert department is not None and position is not None
    request_info = {
        "department": local_name(department),
        "position": local_name(position),
    }

    employees: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []

    rows = list(
        graph.query(
            EMPLOYEES_QUERY,
            initBindings={"department": department, "position": position},
        )
    )
    for row in rows:
        employee_uri: URIRef = row.employee
        candidate = {
            "uri": local_name(employee_uri),
            "name": (
                str(row.employeeLabel)
                if row.employeeLabel
                else local_name(employee_uri)
            ),
            "position": (
                str(row.positionLabel)
                if row.positionLabel
                else local_name(position)
            ),
        }

        schedule_row = next(
            iter(
                graph.query(
                    SCHEDULE_QUERY,
                    initBindings={"employee": employee_uri},
                )
            ),
            None,
        )
        if schedule_row is None:
            excluded.append({**candidate, "reason": "missing_schedule"})
        else:
            schedule_uri = schedule_row.schedule
            employees.append(
                {
                    **candidate,
                    "schedule": local_name(schedule_uri),
                    "schedule_name": (
                        str(schedule_row.scheduleLabel)
                        if schedule_row.scheduleLabel
                        else local_name(schedule_uri)
                    ),
                }
            )

    if not employees:
        message = "Подходящих сотрудников с графиком работы нет (пустой результат)"
        status = "empty"
    else:
        message = f"Найдено сотрудников: {len(employees)}"
        status = "ok"

    return ProcessingResult(
        status=status,
        message=message,
        employees=employees,
        excluded=excluded,
        request=request_info,
    )


class QueryAgent(Agent):
    class QueryBehaviour(CyclicBehaviour):
        async def run(self) -> None:
            msg = await self.receive(timeout=0.5)
            if msg is None:
                return

            reply = msg.make_reply()
            reply.thread = msg.thread
            reply.set_metadata("ontology", "workingtime/1")
            reply.set_metadata("protocol", "semantic-query/1")
            reply.set_metadata("content-type", "application/json")
            try:
                request = json.loads(msg.body) if msg.body else None
                if not isinstance(request, dict):
                    raise ValueError("Тело запроса должно быть JSON-объектом")
                result = process_request(self.agent.graph, request)
                reply.set_metadata(
                    "performative",
                    "inform" if result.status in ("ok", "empty") else "refuse",
                )
                reply.body = json.dumps(
                    result.as_dict(), ensure_ascii=False, default=str
                )
                logging.info(
                    "query thread=%s status=%s employees=%d",
                    msg.thread,
                    result.status,
                    len(result.employees),
                )
            except (json.JSONDecodeError, ValueError) as error:
                logging.warning("invalid request thread=%s: %s", msg.thread, error)
                reply.set_metadata("performative", "refuse")
                reply.body = json.dumps(
                    {"status": "refused", "message": str(error)},
                    ensure_ascii=False,
                )
            except Exception:
                logging.exception("internal error thread=%s", msg.thread)
                reply.set_metadata("performative", "failure")
                reply.body = json.dumps(
                    {"status": "error", "message": "Внутренняя ошибка обработки"},
                    ensure_ascii=False,
                )
            await self.send(reply)

    async def setup(self) -> None:
        self.graph = Graph()
        self.graph.parse(str(ONTOLOGY_FILE), format="xml")
        logging.info("RDF loaded: %d triples", len(self.graph))
        template = Template()
        template.set_metadata("performative", "request")
        template.set_metadata("ontology", "workingtime/1")
        template.set_metadata("protocol", "semantic-query/1")
        self.add_behaviour(self.QueryBehaviour(), template)


class ClientAgent(Agent):
    def __init__(self, jid, password, department, position, **kwargs):
        super().__init__(jid, password, **kwargs)
        self.department = department
        self.position = position

    class RequestBehaviour(OneShotBehaviour):
        def __init__(self, department, position, thread):
            super().__init__()
            self.department = department
            self.position = position
            self.thread = thread

        async def run(self) -> None:
            request = Message(to=SERVER_JID)
            request.thread = self.thread
            request.set_metadata("performative", "request")
            request.set_metadata("ontology", "workingtime/1")
            request.set_metadata("protocol", "semantic-query/1")
            request.set_metadata("content-type", "application/json")
            request.body = json.dumps(
                {"department": self.department, "position": self.position},
                ensure_ascii=False,
            )
            logging.info("send thread=%s body=%s", self.thread, request.body)
            await self.send(request)

            answer = await self.receive(timeout=TIMEOUT)
            if answer is None:
                print("timeout")
                logging.warning("timeout thread=%s", self.thread)
            elif str(answer.sender or "").split("/", 1)[0] != SERVER_JID:
                print(f"wrong sender: {answer.sender}")
            elif answer.thread != self.thread:
                print(f"wrong thread: {answer.thread}")
            else:
                print(answer.get_metadata("performative"))
                print(answer.body)
                logging.info(
                    "answer thread=%s performative=%s body=%s",
                    answer.thread,
                    answer.get_metadata("performative"),
                    answer.body,
                )

        async def on_end(self) -> None:
            await self.agent.stop()

    async def setup(self) -> None:
        self.thread = f"workingtime-query-{self.department}-{self.position}"
        response = Template()
        response.thread = self.thread
        self.request = self.RequestBehaviour(
            self.department, self.position, self.thread
        )
        self.add_behaviour(self.request, response)


def parse_args() -> tuple[str, str]:
    department = (
        sys.argv[1].strip() if len(sys.argv) > 1 else "Отдел_Разработки"
    )
    position = sys.argv[2].strip() if len(sys.argv) > 2 else "Программист"
    return department, position


async def main() -> None:
    department, position = parse_args()
    query = QueryAgent(SERVER_JID, PASSWORD, port=CLIENT_PORT)
    client = ClientAgent(
        CLIENT_JID, PASSWORD, department, position, port=CLIENT_PORT
    )
    await query.start(auto_register=True)
    await client.start(auto_register=True)
    await client.request.join(timeout=15)
    await query.stop()


def run() -> None:
    """Запуск со встроенным XMPP-сервером на свободных портах 5223/5270."""
    import inspect

    # SPADE 4.3+: порты встроенного сервера задаются через xmpp_server_options.
    if "xmpp_server_options" in inspect.signature(spade.run).parameters:
        spade.run(
            main(),
            embedded_xmpp_server=True,
            xmpp_server_options={
                "host": "localhost",
                "database_in_memory": True,
                "client_port": CLIENT_PORT,
                "server_port": XMPP_SERVER_PORT,
            },
        )
        return

    # SPADE 4.1.x: подменяем Parameters у контейнера.
    import spade.container as container
    from pyjabber.server_parameters import Parameters

    _real_server = container.Server

    def _server_on_free_ports(*args, **kwargs):
        return _real_server(
            Parameters(
                host="localhost",
                database_in_memory=True,
                client_port=CLIENT_PORT,
                server_port=XMPP_SERVER_PORT,
            )
        )

    container.Server = _server_on_free_ports
    spade.run(main(), embedded_xmpp_server=True)


if __name__ == "__main__":
    setup_logging()
    run()
