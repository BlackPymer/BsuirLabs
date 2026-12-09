"""ЛР3, вариант 26 — два агента SPADE для предметной области
«Управление персоналом».

Пример построен по образцу раздела 8.10 методички: один файл, агент
обработки знаний QueryAgent и агент-клиент ClientAgent, встроенный
XMPP-сервер SPADE.

Запуск:
    python semantic_spade_agents.py department_it position_ml_developer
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

PM = Namespace("http://mois.bguir.by/ontology/personnel-management#")
PASSWORD = os.getenv("SPADE_PASSWORD", "password")
SERVER_JID = "knowledge-server@localhost"
CLIENT_JID = "hr-client@localhost"
CLIENT_PORT = 5223
XMPP_SERVER_PORT = 5270
TIMEOUT = 10.0

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX pm:   <http://mois.bguir.by/ontology/personnel-management#>
"""

EMPLOYEES_QUERY = PREFIXES + """
SELECT ?employee ?employeeName ?positionName ?supervisor
WHERE {
  ?employee rdf:type/rdfs:subClassOf* pm:StaffEmployee ;
            pm:fullName ?employeeName ;
            pm:worksIn ?department ;
            pm:holdsPosition ?position .
  ?position rdfs:label ?positionName .
  FILTER(LANG(?positionName) = "ru")
  OPTIONAL { ?employee pm:hasSupervisor ?supervisor . }
}
ORDER BY ?employeeName
"""

HEAD_QUERY = PREFIXES + """
SELECT ?head ?headName ?headPositionName
WHERE {
  ?head pm:isHeadOf ?department ;
        pm:fullName ?headName ;
        pm:holdsPosition ?headPosition .
  ?headPosition rdfs:label ?headPositionName .
  FILTER(LANG(?headPositionName) = "ru")
}
ORDER BY ?headName
"""

TYPE_QUERY = PREFIXES + """
ASK {
  ?entity rdf:type/rdfs:subClassOf* ?class .
}
"""

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(
    filename="logs/spade.log",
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
    return PM[value]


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
    head: dict[str, str] | None = None
    employees: list[dict[str, str]] = field(default_factory=list)
    excluded: list[dict[str, str]] = field(default_factory=list)
    request: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "message": self.message,
            "request": self.request,
            "head": self.head,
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

    department = resolve_entity(department_value)
    position = resolve_entity(position_value)
    request = {"department": local_name(department), "position": local_name(position)}

    if not exists(graph, department):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Подразделение не найдено: {department_value}",
            request=request,
        )
    if not is_instance(graph, department, PM.Department):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Аргумент не является подразделением: {department_value}",
            request=request,
        )
    if not exists(graph, position):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Должность не найдена: {position_value}",
            request=request,
        )
    if not is_instance(graph, position, PM.Position):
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

    head_row = next(
        iter(graph.query(HEAD_QUERY, initBindings={"department": department})), None
    )
    head = None
    head_uri = None
    if head_row is not None:
        head_uri = head_row.head
        head = {
            "uri": local_name(head_row.head),
            "name": str(head_row.headName),
            "position": str(head_row.headPositionName),
        }

    employees = []
    excluded = []
    rows = list(
        graph.query(
            EMPLOYEES_QUERY,
            initBindings={"department": department, "position": position},
        )
    )
    for row in rows:
        employee_uri = row.employee
        supervisor = row.supervisor
        candidate = {
            "uri": local_name(employee_uri),
            "name": str(row.employeeName),
            "position": str(row.positionName),
        }
        if head_uri is None:
            excluded.append({**candidate, "reason": "department_has_no_head"})
        elif employee_uri == head_uri:
            excluded.append({**candidate, "reason": "is_department_head"})
        elif supervisor != head_uri:
            excluded.append(
                {
                    **candidate,
                    "reason": "supervisor_mismatch",
                    "supervisor": local_name(supervisor) if supervisor else "",
                }
            )
        else:
            employees.append(
                {
                    **candidate,
                    "supervisor": local_name(supervisor),
                }
            )

    if head_uri is None:
        message = "У подразделения не задан руководитель — согласование невозможно"
        status = "empty"
    elif not employees:
        message = "Подходящих сотрудников нет (пустой результат)"
        status = "empty"
    else:
        message = f"Найдено сотрудников: {len(employees)}"
        status = "ok"

    return ProcessingResult(
        status=status,
        message=message,
        head=head,
        employees=employees,
        excluded=excluded,
        request=request_info,
    )


class QueryAgent(Agent):
    class QueryBehaviour(CyclicBehaviour):
        async def run(self):
            msg = await self.receive(timeout=0.5)
            if msg is None:
                return

            reply = msg.make_reply()
            reply.thread = msg.thread
            reply.set_metadata("ontology", "personnel/1")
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

    async def setup(self):
        self.graph = Graph()
        self.graph.parse("data/personnel_management.ttl", format="turtle")
        logging.info("RDF loaded: %d triples", len(self.graph))
        template = Template()
        template.set_metadata("performative", "request")
        template.set_metadata("ontology", "personnel/1")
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

        async def run(self):
            request = Message(to=SERVER_JID)
            request.thread = self.thread
            request.set_metadata("performative", "request")
            request.set_metadata("ontology", "personnel/1")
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
                self.exit_code = "timeout"
            elif str(answer.sender or "").split("/", 1)[0] != SERVER_JID:
                print(f"wrong sender: {answer.sender}")
                self.exit_code = "wrong-sender"
            elif answer.thread != self.thread:
                print(f"wrong thread: {answer.thread}")
                self.exit_code = "wrong-thread"
            else:
                print(answer.get_metadata("performative"))
                print(answer.body)
                logging.info(
                    "answer thread=%s performative=%s body=%s",
                    answer.thread,
                    answer.get_metadata("performative"),
                    answer.body,
                )
                self.exit_code = answer.get_metadata("performative")

        async def on_end(self):
            await self.agent.stop()

    async def setup(self):
        self.thread = f"personnel-query-{self.department}-{self.position}"
        response = Template()
        response.thread = self.thread
        self.request = self.RequestBehaviour(
            self.department, self.position, self.thread
        )
        self.add_behaviour(self.request, response)


def parse_args():
    department = sys.argv[1].strip() if len(sys.argv) > 1 else "department_it"
    position = sys.argv[2].strip() if len(sys.argv) > 2 else "position_ml_developer"
    return department, position


async def main():
    department, position = parse_args()
    query = QueryAgent(SERVER_JID, PASSWORD, port=CLIENT_PORT)
    client = ClientAgent(
        CLIENT_JID, PASSWORD, department, position, port=CLIENT_PORT
    )
    await query.start(auto_register=True)
    await client.start(auto_register=True)
    await client.request.join(timeout=15)
    await query.stop()


if __name__ == "__main__":
    # Порты 5222/5269 на этой машине заняты Prosody, поэтому встроенный
    # XMPP-сервер запускается на 5223/5270. Если Prosody остановлен, блок
    # можно убрать и оставить только spade.run(main(), ...).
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
