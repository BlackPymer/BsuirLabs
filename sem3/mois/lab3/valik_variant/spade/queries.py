"""SPARQL-запросы и логика обработки знаний для ЛР3 (вариант 26).

Задача: для заданного подразделения и должности подобрать штатных
сотрудников, которых можно назначить исполнителями, и вернуть
руководителя подразделения для согласования.

Дополнительное условие: непосредственным руководителем сотрудника
должен быть именно руководитель этого подразделения; сам руководитель
из выборки исключается.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rdflib import Graph, Literal, Namespace, URIRef

PM = Namespace("http://mois.bguir.by/ontology/personnel-management#")
RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX pm:   <http://mois.bguir.by/ontology/personnel-management#>
"""

# Q1. Кандидаты: штатные сотрудники подразделения на заданной должности.
# Параметры: ?department, ?position (подставляются через initBindings).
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

# Q2. Руководитель подразделения и его должность.
# Параметр: ?department.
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


def local_name(term: Any) -> str:
    """Локальное имя URI или строковое значение литерала."""
    if isinstance(term, URIRef):
        text = str(term)
        return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
    if isinstance(term, Literal):
        return str(term)
    return str(term)


def resolve_entity(value: str) -> URIRef:
    """Принимает local name (department_it) или полный URI."""
    value = value.strip()
    if value.startswith(("http://", "https://")):
        return URIRef(value)
    return PM[value]


@dataclass
class ProcessingResult:
    status: str  # ok | empty | refused | error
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


def _is_instance(graph: Graph, entity: URIRef, class_uri: URIRef) -> bool:
    return bool(
        graph.query(
            TYPE_QUERY,
            initBindings={"entity": entity, "class": class_uri},
        ).askAnswer
    )


def _exists(graph: Graph, entity: URIRef) -> bool:
    return next(graph.triples((entity, None, None)), None) is not None


def validate_arguments(
    graph: Graph, department_value: Any, position_value: Any
) -> tuple[URIRef | None, URIRef | None, ProcessingResult | None]:
    """Проверка обязательности, существования и класса аргументов."""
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

    if not _exists(graph, department):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Подразделение не найдено: {department_value}",
            request=request,
        )
    if not _is_instance(graph, department, PM.Department):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Аргумент не является подразделением: {department_value}",
            request=request,
        )
    if not _exists(graph, position):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Должность не найдена: {position_value}",
            request=request,
        )
    if not _is_instance(graph, position, PM.Position):
        return None, None, ProcessingResult(
            status="refused",
            message=f"Аргумент не является должностью: {position_value}",
            request=request,
        )

    return department, position, None


def process_request(graph: Graph, request: dict[str, Any]) -> ProcessingResult:
    """Основной алгоритм: два SPARQL-запроса + дополнительное условие."""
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

    head: dict[str, str] | None = None
    head_uri: URIRef | None = None
    if head_row is not None:
        head_uri = head_row.head
        head = {
            "uri": local_name(head_row.head),
            "name": str(head_row.headName),
            "position": str(head_row.headPositionName),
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
