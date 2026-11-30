"""ЛР3, вариант 26 — агентная система SPADE для предметной области
«Управление персоналом».

Запуск:
    python main.py                 # сервер + набор тестовых сценариев
    python main.py --mode cli      # сервер + интерактивный клиент
    python main.py --mode both     # сценарии, затем интерактивный клиент
    python main.py --mode server   # только сервер (для внешнего клиента)

Пароль берётся из переменной окружения SPADE_PASSWORD (файл .env).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import spade
import spade.container as container
from pyjabber.server_parameters import Parameters
from rdflib import Graph
from spade.agent import Agent
from spade.behaviour import CyclicBehaviour, OneShotBehaviour
from spade.message import Message
from spade.template import Template

from queries import local_name, process_request

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
RESULTS_DIR = PROJECT_DIR / "results"
LOGS_DIR = PROJECT_DIR / "logs"
RESULTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

ONTOLOGY_FILE = PROJECT_DIR / "rdf" / "personnel_management.rdf"

ONTOLOGY_NAME = "personnel/1"
PROTOCOL_NAME = "semantic-query/1"
CONTENT_TYPE = "application/json"


def load_dotenv(path: Path) -> None:
    """Минимальный загрузчик .env без внешних зависимостей."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_dotenv(BASE_DIR / ".env")

DOMAIN = os.environ.get("SPADE_DOMAIN", "localhost")
SERVER_JID = os.environ.get("SPADE_SERVER_JID", f"knowledge-server@{DOMAIN}")
CLIENT_JID = os.environ.get("SPADE_CLIENT_JID", f"hr-client@{DOMAIN}")
SCENARIO_JID = os.environ.get("SPADE_SCENARIO_JID", f"scenario-client@{DOMAIN}")
PASSWORD = os.environ.get("SPADE_PASSWORD", "")
CLIENT_PORT = int(os.environ.get("SPADE_CLIENT_PORT", "5223"))
XMPP_SERVER_PORT = int(os.environ.get("SPADE_XMPP_SERVER_PORT", "5270"))
WEB_HOST = os.environ.get("SPADE_WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.environ.get("SPADE_WEB_PORT", "10000"))
DEFAULT_TIMEOUT = float(os.environ.get("SPADE_TIMEOUT", "10"))
TIMEOUT_TEST = float(os.environ.get("SPADE_TIMEOUT_TEST", "2.5"))

if not PASSWORD:
    raise RuntimeError(
        "Не задан SPADE_PASSWORD. Скопируйте .env.example в .env и укажите пароль."
    )


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("lab3.spade")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    file_handler = logging.FileHandler(LOGS_DIR / "spade.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


LOGGER = setup_logging()
MESSAGES_FILE = RESULTS_DIR / "spade_messages.jsonl"


def log_message(
    direction: str,
    msg: Message,
    body: Any = None,
) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "direction": direction,
        "from": str(msg.sender) if msg.sender else None,
        "to": str(msg.to) if msg.to else None,
        "thread": msg.thread,
        "performative": msg.get_metadata("performative"),
        "ontology": msg.get_metadata("ontology"),
        "protocol": msg.get_metadata("protocol"),
        "content_type": msg.get_metadata("content-type"),
        "body": body if body is not None else msg.body,
    }
    with MESSAGES_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def sender_matches(msg: Message, expected_jid: str) -> bool:
    sender = str(msg.sender or "")
    return sender.split("/", 1)[0].lower() == expected_jid.split("/", 1)[0].lower()


class KnowledgeServerAgent(Agent):
    """Агент обработки знаний: проверяет параметры, выполняет два
    SPARQL-запроса, применяет дополнительное условие и отправляет ответ."""

    class QueryBehaviour(CyclicBehaviour):
        async def run(self) -> None:
            msg = await self.receive(timeout=1)
            if msg is None:
                return

            LOGGER.info(
                "Получен запрос thread=%s from=%s", msg.thread, msg.sender
            )
            log_message("in", msg)

            reply = msg.make_reply()
            reply.thread = msg.thread
            reply.set_metadata("performative", "failure")
            reply.set_metadata("ontology", ONTOLOGY_NAME)
            reply.set_metadata("protocol", PROTOCOL_NAME)
            reply.set_metadata("content-type", CONTENT_TYPE)

            try:
                request = json.loads(msg.body) if msg.body else None
                if not isinstance(request, dict):
                    raise ValueError("Тело запроса должно быть JSON-объектом")
                result = process_request(self.agent.graph, request)
                if result.status == "ok":
                    reply.set_metadata("performative", "inform")
                elif result.status == "empty":
                    reply.set_metadata("performative", "inform")
                elif result.status == "refused":
                    reply.set_metadata("performative", "refuse")
                else:
                    reply.set_metadata("performative", "failure")
                reply.body = json.dumps(
                    result.as_dict(), ensure_ascii=False, default=str
                )
                LOGGER.info(
                    "Ответ thread=%s status=%s employees=%d excluded=%d",
                    msg.thread,
                    result.status,
                    len(result.employees),
                    len(result.excluded),
                )
            except (json.JSONDecodeError, ValueError) as error:
                LOGGER.warning("Некорректный запрос thread=%s: %s", msg.thread, error)
                reply.set_metadata("performative", "refuse")
                reply.body = json.dumps(
                    {
                        "status": "refused",
                        "message": str(error),
                        "request": {},
                        "head": None,
                        "employees": [],
                        "excluded": [],
                    },
                    ensure_ascii=False,
                )
            except Exception as error:  # noqa: BLE001 - ошибка обработки
                LOGGER.exception("Ошибка обработки thread=%s", msg.thread)
                reply.set_metadata("performative", "failure")
                reply.body = json.dumps(
                    {
                        "status": "error",
                        "message": f"Внутренняя ошибка обработки: {error}",
                        "request": {},
                        "head": None,
                        "employees": [],
                        "excluded": [],
                    },
                    ensure_ascii=False,
                )

            log_message("out", reply)
            await self.send(reply)

    async def setup(self) -> None:
        self.graph = Graph()
        self.graph.parse(str(ONTOLOGY_FILE), format="xml")
        LOGGER.info(
            "Загружена RDF-онтология %s (%d троек)",
            ONTOLOGY_FILE,
            len(self.graph),
        )

        template = Template()
        template.set_metadata("performative", "request")
        template.set_metadata("ontology", ONTOLOGY_NAME)
        template.set_metadata("protocol", PROTOCOL_NAME)
        self.add_behaviour(self.QueryBehaviour(), template)


async def receive_for(
    behaviour: CyclicBehaviour | OneShotBehaviour,
    thread: str,
    timeout: float,
) -> Message | None:
    """Ожидание ответа именно с заданным thread (игнорирует чужие)."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        msg = await behaviour.receive(timeout=remaining)
        if msg is None:
            return None
        if msg.thread == thread:
            return msg
        LOGGER.warning(
            "Игнорируется ответ с чужим thread=%s (ожидался %s)",
            msg.thread,
            thread,
        )


def build_request(dept: str, position: str, thread: str) -> Message:
    msg = Message(to=SERVER_JID)
    msg.thread = thread
    msg.set_metadata("performative", "request")
    msg.set_metadata("ontology", ONTOLOGY_NAME)
    msg.set_metadata("protocol", PROTOCOL_NAME)
    msg.set_metadata("content-type", CONTENT_TYPE)
    msg.body = json.dumps(
        {"department": dept, "position": position}, ensure_ascii=False
    )
    return msg


def parse_response(msg: Message | None) -> dict[str, Any]:
    if msg is None:
        return {"status": "timeout", "message": "Ответ не получен за отведённое время"}
    try:
        body = json.loads(msg.body)
    except (TypeError, json.JSONDecodeError):
        body = {"raw": msg.body}
    return {
        "performative": msg.get_metadata("performative"),
        "thread": msg.thread,
        "sender": str(msg.sender) if msg.sender else None,
        "body": body,
    }


SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "S1",
        "description": "Корректные аргументы, несколько подходящих сотрудников",
        "department": "department_it",
        "position": "position_ml_developer",
    },
    {
        "id": "S2",
        "description": "Корректные аргументы, подходящих сотрудников нет",
        "department": "department_hr",
        "position": "position_qa",
    },
    {
        "id": "S3",
        "description": "Кандидат есть, но исключён дополнительным условием",
        "department": "department_it",
        "position": "position_qa",
    },
    {
        "id": "S4",
        "description": "Отсутствует обязательный аргумент position",
        "department": "department_it",
        "position": None,
    },
    {
        "id": "S5",
        "description": "Недопустимый класс аргумента department (организация)",
        "department": "organization_it_soft",
        "position": "position_ml_developer",
    },
    {
        "id": "S6",
        "description": "Повторный запрос с теми же аргументами",
        "department": "department_it",
        "position": "position_ml_developer",
    },
    {
        "id": "S7",
        "description": "Несуществующая должность",
        "department": "department_it",
        "position": "position_ceo",
    },
]


class ScenarioClientAgent(Agent):
    """Однократный прогон тестовых сценариев (OneShotBehaviour)."""

    class ScenarioBehaviour(OneShotBehaviour):
        async def run(self) -> None:
            records: list[dict[str, Any]] = []
            started_at = datetime.now(timezone.utc).isoformat()

            for scenario in SCENARIOS:
                thread = f"scenario-{scenario['id'].lower()}-{int(time.time() * 1000)}"
                msg = build_request(
                    scenario["department"] or "",
                    scenario["position"] or "",
                    thread,
                )
                if scenario["position"] is None:
                    msg.body = json.dumps(
                        {"department": scenario["department"]}, ensure_ascii=False
                    )
                log_message("out", msg)
                started = time.monotonic()
                await self.send(msg)
                answer = await receive_for(self, thread, DEFAULT_TIMEOUT)
                elapsed = round(time.monotonic() - started, 3)
                parsed = parse_response(answer)
                thread_ok = bool(answer and answer.thread == thread)
                sender_ok = bool(answer and sender_matches(answer, SERVER_JID))
                record = {
                    **scenario,
                    "thread": thread,
                    "elapsed_s": elapsed,
                    "thread_ok": thread_ok,
                    "sender_ok": sender_ok,
                    "response": parsed,
                }
                records.append(record)
                LOGGER.info(
                    "Сценарий %s: status=%s, thread_ok=%s, elapsed=%.3fs",
                    scenario["id"],
                    parsed.get("body", {}).get("status"),
                    thread_ok,
                    elapsed,
                )

            timeout_record = await self._timeout_scenario()
            parallel_record = await self._parallel_scenarios()

            summary = {
                "total": len(records),
                "ok": sum(
                    1
                    for r in records
                    if r["response"].get("body", {}).get("status") == "ok"
                ),
                "empty": sum(
                    1
                    for r in records
                    if r["response"].get("body", {}).get("status") == "empty"
                ),
                "refused": sum(
                    1
                    for r in records
                    if r["response"].get("body", {}).get("status") == "refused"
                ),
                "timeout_ok": timeout_record["timed_out"],
                "parallel_threads_ok": parallel_record["all_threads_matched"],
            }

            output = {
                "generated_at": started_at,
                "server_jid": SERVER_JID,
                "ontology": ONTOLOGY_NAME,
                "protocol": PROTOCOL_NAME,
                "scenarios": records,
                "timeout_scenario": timeout_record,
                "parallel_scenario": parallel_record,
                "summary": summary,
            }
            (RESULTS_DIR / "spade_scenarios.json").write_text(
                json.dumps(output, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            LOGGER.info("Результаты сценариев сохранены в %s", RESULTS_DIR)

        async def _timeout_scenario(self) -> dict[str, Any]:
            thread = f"scenario-timeout-{int(time.time() * 1000)}"
            msg = build_request(
                "department_it", "position_ml_developer", thread
            )
            # Намеренно нарушаем протокол: сервер не должен маршрутизировать
            # сообщение, поэтому клиент обязан зафиксировать timeout.
            msg.set_metadata("protocol", "semantic-query/2")
            log_message("out", msg)
            started = time.monotonic()
            await self.send(msg)
            answer = await receive_for(self, thread, TIMEOUT_TEST)
            elapsed = round(time.monotonic() - started, 3)
            timed_out = answer is None
            LOGGER.info(
                "Сценарий timeout: timed_out=%s, elapsed=%.3fs", timed_out, elapsed
            )
            return {
                "thread": thread,
                "timeout_s": TIMEOUT_TEST,
                "timed_out": timed_out,
                "elapsed_s": elapsed,
                "response": parse_response(answer),
            }

        async def _parallel_scenarios(self) -> dict[str, Any]:
            stamp = int(time.time() * 1000)
            requests = [
                {
                    "thread": f"parallel-{stamp}-1",
                    "department": "department_it",
                    "position": "position_ml_developer",
                },
                {
                    "thread": f"parallel-{stamp}-2",
                    "department": "department_it",
                    "position": "position_qa",
                },
                {
                    "thread": f"parallel-{stamp}-3",
                    "department": "department_hr",
                    "position": "position_qa",
                },
            ]
            for item in requests:
                msg = build_request(
                    item["department"], item["position"], item["thread"]
                )
                log_message("out", msg)
                await self.send(msg)

            pending = {item["thread"] for item in requests}
            replies: dict[str, dict[str, Any]] = {}
            deadline = time.monotonic() + DEFAULT_TIMEOUT
            while pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                msg = await self.receive(timeout=remaining)
                if msg is None:
                    break
                if msg.thread in pending:
                    pending.remove(msg.thread)
                    replies[msg.thread] = parse_response(msg)

            all_matched = not pending and all(
                replies.get(item["thread"], {})
                .get("body", {})
                .get("request", {})
                .get("department")
                == item["department"]
                for item in requests
            )
            LOGGER.info(
                "Параллельные запросы: получено %d из %d, threads_ok=%s",
                len(replies),
                len(requests),
                all_matched,
            )
            return {
                "requests": requests,
                "received": len(replies),
                "missing_threads": sorted(pending),
                "all_threads_matched": all_matched,
                "replies": replies,
            }

    async def setup(self) -> None:
        self.scenario = self.ScenarioBehaviour()
        self.add_behaviour(self.scenario)


class InteractiveClientAgent(Agent):
    """Консольный пользовательский вызов (CyclicBehaviour)."""

    class CliBehaviour(CyclicBehaviour):
        async def run(self) -> None:
            try:
                department = await asyncio.to_thread(
                    input, "Подразделение [department_it]: "
                )
                if not department.strip():
                    await self.agent.stop()
                    return
                position = await asyncio.to_thread(
                    input, "Должность [position_ml_developer]: "
                )
            except EOFError:
                await self.agent.stop()
                return

            department = department.strip() or "department_it"
            position = position.strip() or "position_ml_developer"
            thread = f"cli-{int(time.time() * 1000)}"
            msg = build_request(department, position, thread)
            log_message("out", msg)
            await self.send(msg)
            started = time.monotonic()
            answer = await receive_for(self, thread, DEFAULT_TIMEOUT)
            elapsed = round(time.monotonic() - started, 3)

            if answer is None:
                print("Тайм-аут: ответ не получен")
                return
            if not sender_matches(answer, SERVER_JID):
                print(f"Ответ от неожиданного отправителя: {answer.sender}")
                return

            parsed = parse_response(answer)
            body = parsed.get("body", {})
            print(f"\nperformative: {parsed.get('performative')}")
            print(f"status: {body.get('status')}  ({elapsed:.3f} с)")
            print(f"message: {body.get('message')}")
            head = body.get("head")
            if head:
                print(f"руководитель: {head['name']} — {head['position']}")
            employees = body.get("employees") or []
            print(f"исполнители ({len(employees)}):")
            for employee in employees:
                print(
                    f"  - {employee['name']} — {employee['position']} "
                    f"(руководитель: {employee.get('supervisor', '—')})"
                )
            if body.get("excluded"):
                print("исключены:")
                for excluded in body["excluded"]:
                    print(
                        f"  - {excluded['name']}: {excluded.get('reason')} "
                        f"{excluded.get('supervisor', '')}"
                    )
            print()

    async def setup(self) -> None:
        self.cli = self.CliBehaviour()
        self.add_behaviour(self.cli)


async def main(mode: str) -> None:
    server = KnowledgeServerAgent(
        SERVER_JID,
        PASSWORD,
        port=CLIENT_PORT,
        verify_security=False,
    )
    if os.environ.get("SPADE_WEB", "0") == "1":
        server.web.start(hostname=WEB_HOST, port=WEB_PORT)
        LOGGER.info("Веб-монитор: http://%s:%d", WEB_HOST, WEB_PORT)

    await server.start(auto_register=True)
    LOGGER.info("Сервер %s запущен", SERVER_JID)

    if mode in {"scenarios", "both"}:
        scenario_client = ScenarioClientAgent(
            SCENARIO_JID,
            PASSWORD,
            port=CLIENT_PORT,
            verify_security=False,
        )
        await scenario_client.start(auto_register=True)
        await scenario_client.scenario.join()
        await scenario_client.stop()
        LOGGER.info("Сценарный клиент завершён")

    if mode in {"cli", "both"}:
        client = InteractiveClientAgent(
            CLIENT_JID,
            PASSWORD,
            port=CLIENT_PORT,
            verify_security=False,
        )
        await client.start(auto_register=True)
        await client.cli.join()
        await client.stop()
        LOGGER.info("Интерактивный клиент завершён")

    if mode == "server":
        LOGGER.info("Сервер работает. Остановка: Ctrl+C")
        while True:
            await asyncio.sleep(3600)

    await server.stop()
    LOGGER.info("Сервер остановлен")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ЛР3 SPADE — управление персоналом")
    parser.add_argument(
        "--mode",
        choices=["scenarios", "cli", "both", "server"],
        default="scenarios",
        help="режим запуска",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    _real_server = container.Server

    def _server_with_alt_ports(param=None):  # noqa: ANN001
        return _real_server(
            Parameters(
                host="localhost",
                database_in_memory=True,
                client_port=CLIENT_PORT,
                server_port=XMPP_SERVER_PORT,
            )
        )

    container.Server = _server_with_alt_ports

    try:
        spade.run(main(args.mode), embedded_xmpp_server=True)
    except KeyboardInterrupt:
        LOGGER.info("Остановлено пользователем")
