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
import spade.container as container
from pyjabber.server_parameters import Parameters

PM = Namespace(
    "http://www.semanticweb.org/dashulya/ontologies/2026/8/untitled-ontology-3#"
)
PASSWORD = os.getenv("SPADE_PASSWORD", "password")
SERVER_JID = "knowledge-server@localhost"
CLIENT_JID = "procurement-client@localhost"
CLIENT_PORT = 5223
XMPP_SERVER_PORT = 5270
TIMEOUT = 10.0

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX pm:   <http://www.semanticweb.org/dashulya/ontologies/2026/8/untitled-ontology-3#>
"""

SUPPLIERS_QUERY = PREFIXES + """
SELECT ?supplier ?supplierName ?product ?productName ?quantity
WHERE {
  ?product rdf:type/rdfs:subClassOf* pm:Product ;
           pm:belongsToCategory ?category ;
           pm:hasSupplier ?supplier .
  ?supplier rdf:type/rdfs:subClassOf* pm:Supplier .
  OPTIONAL { ?supplier rdfs:label ?supplierName . }
  OPTIONAL { ?product rdfs:label ?productName . }
  OPTIONAL { ?product pm:quantity ?quantity . }
}
ORDER BY ?supplierName ?productName
"""

APPROVER_QUERY = PREFIXES + """
SELECT DISTINCT ?approver ?approverName ?request
WHERE {
  ?request rdf:type/rdfs:subClassOf* pm:PurchaseRequest ;
           pm:approvedBy ?approver .
  ?approver rdf:type/rdfs:subClassOf* pm:Employee ;
            pm:belongsToDepartment ?department .
  OPTIONAL { ?approver rdfs:label ?approverName . }
}
ORDER BY ?approverName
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


def label(graph: Graph, entity: URIRef, lang: str = "ru") -> str:
    """Название сущности: сначала литерал нужного языка, затем любой."""
    for value in graph.objects(entity, RDFS.label):
        if isinstance(value, Literal) and value.language == lang:
            return str(value)
    value = graph.value(entity, RDFS.label)
    return str(value) if value is not None else local_name(entity)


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
    approver: dict[str, str] | None = None
    suppliers: list[dict[str, Any]] = field(default_factory=list)
    excluded: list[dict[str, Any]] = field(default_factory=list)
    relations: list[dict[str, str]] = field(default_factory=list)
    request: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "message": self.message,
            "request": self.request,
            "approver": self.approver,
            "suppliers": self.suppliers,
            "excluded": self.excluded,
            "relations": self.relations,
        }


def validate_arguments(
    graph: Graph, department_value: Any, category_value: Any
) -> tuple[URIRef | None, URIRef | None, ProcessingResult | None]:
    if department_value is None or category_value is None:
        missing = []
        if department_value is None:
            missing.append("department")
        if category_value is None:
            missing.append("category")
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Не заданы обязательные параметры: " + ", ".join(missing),
                request={
                    "department": (
                        "" if department_value is None else str(department_value)
                    ),
                    "category": "" if category_value is None else str(category_value),
                },
            ),
        )

    if not isinstance(department_value, str) or not isinstance(category_value, str):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Параметры department и category должны быть строками",
                request={
                    "department": str(department_value),
                    "category": str(category_value),
                },
            ),
        )

    if not department_value.strip() or not category_value.strip():
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message="Параметры department и category не должны быть пустыми",
                request={
                    "department": department_value.strip(),
                    "category": category_value.strip(),
                },
            ),
        )

    department = resolve_entity(department_value)
    category = resolve_entity(category_value)
    request = {"department": local_name(department), "category": local_name(category)}

    if not exists(graph, department):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message=f"Подразделение не найдено: {department_value}",
                request=request,
            ),
        )
    if not is_instance(graph, department, PM.Department):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message=f"Аргумент не является подразделением: {department_value}",
                request=request,
            ),
        )
    if not exists(graph, category):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message=f"Категория не найдена: {category_value}",
                request=request,
            ),
        )
    if not is_instance(graph, category, PM.Category):
        return (
            None,
            None,
            ProcessingResult(
                status="refused",
                message=f"Аргумент не является категорией: {category_value}",
                request=request,
            ),
        )

    return department, category, None


def process_request(graph: Graph, request: dict[str, Any]) -> ProcessingResult:
    department, category, error = validate_arguments(
        graph, request.get("department"), request.get("category")
    )
    if error is not None:
        return error

    assert department is not None and category is not None
    request_info = {
        "department": local_name(department),
        "category": local_name(category),
    }
    department_name = label(graph, department)
    category_name = label(graph, category)

    relations: list[dict[str, str]] = []

    approver_row = next(
        iter(graph.query(APPROVER_QUERY, initBindings={"department": department})), None
    )
    approver = None
    approver_uri = None
    request_uri = None
    if approver_row is not None:
        approver_uri = approver_row.approver
        request_uri = getattr(approver_row, "request", None)
        approver = {
            "uri": local_name(approver_row.approver),
            "name": (
                str(approver_row.approverName)
                if approver_row.approverName is not None
                else local_name(approver_row.approver)
            ),
            "department": local_name(department),
            "departmentName": department_name,
        }
        if request_uri is not None:
            approver["request"] = local_name(request_uri)
        relations.append(
            {
                "subject": local_name(approver_row.approver),
                "predicate": "pm:belongsToDepartment",
                "object": local_name(department),
            }
        )
        if request_uri is not None:
            relations.append(
                {
                    "subject": local_name(request_uri),
                    "predicate": "pm:approvedBy",
                    "object": local_name(approver_row.approver),
                }
            )

    grouped: dict[str, dict[str, Any]] = {}
    rows = list(graph.query(SUPPLIERS_QUERY, initBindings={"category": category}))
    for row in rows:
        supplier_key = str(row.supplier)
        group = grouped.setdefault(
            supplier_key,
            {
                "uri": local_name(row.supplier),
                "name": (
                    str(row.supplierName)
                    if row.supplierName is not None
                    else local_name(row.supplier)
                ),
                "category": local_name(category),
                "categoryName": category_name,
                "products": [],
                "_uri": row.supplier,
            },
        )
        quantity = 0
        if row.quantity is not None:
            value = row.quantity.toPython()
            quantity = int(value) if isinstance(value, (int, float)) else 0
        product = {
            "uri": local_name(row.product),
            "name": (
                str(row.productName)
                if row.productName is not None
                else local_name(row.product)
            ),
            "quantity": quantity,
            "supplier": local_name(row.supplier),
            "category": local_name(category),
            "categoryName": category_name,
        }
        group["products"].append(product)
        relations.extend(
            [
                {
                    "subject": product["uri"],
                    "predicate": "pm:hasSupplier",
                    "object": group["uri"],
                },
                {
                    "subject": product["uri"],
                    "predicate": "pm:belongsToCategory",
                    "object": local_name(category),
                },
                {
                    "subject": product["uri"],
                    "predicate": "pm:quantity",
                    "object": str(quantity),
                },
            ]
        )

    suppliers = []
    excluded = []
    for group in grouped.values():
        supplier_uri = group.pop("_uri")
        candidate = {
            "uri": group["uri"],
            "name": group["name"],
            "category": group["category"],
            "categoryName": group["categoryName"],
            "products": group["products"],
        }
        if approver_uri is None:
            excluded.append({**candidate, "reason": "department_has_no_approver"})
        elif not is_instance(graph, supplier_uri, PM.LocalSupplier):
            excluded.append({**candidate, "reason": "foreign_supplier"})
        elif not any(product["quantity"] > 0 for product in candidate["products"]):
            excluded.append({**candidate, "reason": "out_of_stock"})
        else:
            suppliers.append(candidate)

    suppliers.sort(key=lambda item: item["name"])

    # Убираем возможные дубли связей, сохраняя порядок.
    unique_relations: list[dict[str, str]] = []
    seen_relations: set[tuple[str, str, str]] = set()
    for relation in relations:
        key = (
            relation["subject"],
            relation["predicate"],
            relation["object"],
        )
        if key not in seen_relations:
            seen_relations.add(key)
            unique_relations.append(relation)

    if approver_uri is None:
        message = "У подразделения нет ответственного за согласование"
        status = "empty"
    elif not suppliers:
        message = "Подходящих поставщиков нет (пустой результат)"
        status = "empty"
    else:
        message = f"Найдено поставщиков: {len(suppliers)}"
        status = "ok"

    return ProcessingResult(
        status=status,
        message=message,
        approver=approver,
        suppliers=suppliers,
        excluded=excluded,
        relations=unique_relations,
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
            reply.set_metadata("ontology", "procurement/1")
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
                    "query thread=%s status=%s suppliers=%d",
                    msg.thread,
                    result.status,
                    len(result.suppliers),
                )
            except (json.JSONDecodeError, ValueError) as error:
                logging.warning("invalid request thread=%s: %s", msg.thread, error)
                reply.set_metadata("performative", "refuse")
                reply.body = json.dumps(
                    {"status": "refused", "message": str(error), "relations": []},
                    ensure_ascii=False,
                )
            except Exception:
                logging.exception("internal error thread=%s", msg.thread)
                reply.set_metadata("performative", "failure")
                reply.body = json.dumps(
                    {"status": "error", "message": "Внутренняя ошибка обработки", "relations": []},
                    ensure_ascii=False,
                )
            await self.send(reply)

    async def setup(self):
        self.graph = Graph()
        self.graph.parse("data/procurement_management.ttl", format="turtle")
        logging.info("RDF loaded: %d triples", len(self.graph))
        template = Template()
        template.set_metadata("performative", "request")
        template.set_metadata("ontology", "procurement/1")
        template.set_metadata("protocol", "semantic-query/1")
        self.add_behaviour(self.QueryBehaviour(), template)


class ClientAgent(Agent):
    def __init__(self, jid, password, department, category, **kwargs):
        super().__init__(jid, password, **kwargs)
        self.department = department
        self.category = category

    class RequestBehaviour(OneShotBehaviour):
        def __init__(self, department, category, thread):
            super().__init__()
            self.department = department
            self.category = category
            self.thread = thread

        async def run(self):
            request = Message(to=SERVER_JID)
            request.thread = self.thread
            request.set_metadata("performative", "request")
            request.set_metadata("ontology", "procurement/1")
            request.set_metadata("protocol", "semantic-query/1")
            request.set_metadata("content-type", "application/json")
            request.body = json.dumps(
                {"department": self.department, "category": self.category},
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
        self.thread = f"procurement-query-{self.department}-{self.category}"
        response = Template()
        response.thread = self.thread
        self.request = self.RequestBehaviour(
            self.department, self.category, self.thread
        )
        self.add_behaviour(self.request, response)


def parse_args():
    department = sys.argv[1].strip() if len(sys.argv) > 1 else "Department_IT"
    category = sys.argv[2].strip() if len(sys.argv) > 2 else "Category_IT_Equipment"
    return department, category


async def main():
    department, category = parse_args()
    query = QueryAgent(SERVER_JID, PASSWORD, port=CLIENT_PORT)
    client = ClientAgent(CLIENT_JID, PASSWORD, department, category, port=CLIENT_PORT)
    await query.start(auto_register=True)
    await client.start(auto_register=True)
    await client.request.join(timeout=15)
    await query.stop()


if __name__ == "__main__":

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
