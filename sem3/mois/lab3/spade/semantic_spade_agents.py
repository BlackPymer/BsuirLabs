import json
import logging
import os
import sys
from pathlib import Path

import spade
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import XSD
from spade.agent import Agent
from spade.behaviour import CyclicBehaviour, OneShotBehaviour
from spade.message import Message
from spade.template import Template

EX = Namespace("http://www.bank_system/ontologies/bank#")
PASSWORD = os.getenv("SPADE_PASSWORD", "password")

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(
    filename="logs/spade.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)

QUERY_CLIENTS = """
PREFIX ex: <http://www.bank_system/ontologies/bank#>
SELECT ?client ?clientName ?account ?accountNumber
WHERE {
  ?client a ex:BankClient ;
          ex:hasName ?clientName ;
          ex:ownsAccount ?account .
  ?account ex:hasCurrency ?currency ;
           ex:hasAccountNumber ?accountNumber .
}
"""

QUERY_ACCOUNTS = """
PREFIX ex: <http://www.bank_system/ontologies/bank#>
SELECT ?account ?balance ?status
WHERE {
  ?account a ex:BankAccount ;
           ex:hasBalance ?balance ;
           ex:hasAccountStatus ?status .
  FILTER(?balance >= ?min_balance)
}
"""


class QueryAgent(Agent):
    class QueryBehaviour(CyclicBehaviour):
        async def run(self):
            msg = await self.receive(timeout=5)
            if msg is None:
                return

            reply = msg.make_reply()
            reply.thread = msg.thread
            try:
                request = json.loads(msg.body)
                currency = str(request["currency"]).strip().upper()
                if currency not in ("BYN", "USD"):
                    raise ValueError("currency должна быть BYN или USD")
                min_balance = float(request["min_balance"])
                if min_balance < 0:
                    raise ValueError("min_balance не может быть отрицательным")

                clients = self.query_clients(URIRef(str(EX[currency])))
                accounts = self.query_accounts(
                    Literal(min_balance, datatype=XSD.decimal)
                )
                result = self.combine(clients, accounts)

                logging.info(
                    "query currency=%s min_balance=%s -> %s clients",
                    currency,
                    min_balance,
                    len(result),
                )
                reply.set_metadata("performative", "inform")
                reply.set_metadata("content-type", "application/json")
                reply.body = json.dumps(
                    {
                        "currency": currency,
                        "min_balance": min_balance,
                        "clients": result,
                    },
                    ensure_ascii=False,
                )
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
                logging.warning("invalid request: %s", error)
                reply.set_metadata("performative", "refuse")
                reply.body = json.dumps({"error": str(error)}, ensure_ascii=False)
            except Exception:
                logging.exception("internal error")
                reply.set_metadata("performative", "failure")
                reply.body = json.dumps(
                    {"error": "internal-error"}, ensure_ascii=False
                )
            await self.send(reply)

        def query_clients(self, currency_uri):
            rows = self.agent.graph.query(
                QUERY_CLIENTS,
                initBindings={"currency": currency_uri},
            )
            return {
                str(row.account): {
                    "client": str(row.client),
                    "name": str(row.clientName),
                    "account": str(row.account),
                    "account_number": str(row.accountNumber),
                }
                for row in rows
            }

        def query_accounts(self, min_balance):
            rows = self.agent.graph.query(
                QUERY_ACCOUNTS,
                initBindings={"min_balance": min_balance},
            )
            return {
                str(row.account): {
                    "balance": float(row.balance),
                    "status": str(row.status),
                }
                for row in rows
            }

        def combine(self, clients, accounts):
            result = []
            for account_uri, client in clients.items():
                account = accounts.get(account_uri)
                if account is None:
                    continue
                if account["status"] != "Active":
                    continue
                result.append(
                    {
                        **client,
                        "balance": account["balance"],
                        "status": account["status"],
                    }
                )
            result.sort(key=lambda item: item["balance"], reverse=True)
            return result

    async def setup(self):
        self.graph = Graph()
        self.graph.parse("data/bank.ttl", format="turtle")
        template = Template()
        template.set_metadata("performative", "request")
        template.set_metadata("ontology", "bank/1")
        self.add_behaviour(self.QueryBehaviour(), template)


class ClientAgent(Agent):
    def __init__(self, jid, password, currency, min_balance, **kwargs):
        super().__init__(jid, password, **kwargs)
        self.currency = currency
        self.min_balance = min_balance

    class RequestBehaviour(OneShotBehaviour):
        def __init__(self, currency, min_balance, thread):
            super().__init__()
            self.currency = currency
            self.min_balance = min_balance
            self.thread = thread

        async def run(self):
            request = Message(to="query@localhost")
            request.thread = self.thread
            request.set_metadata("performative", "request")
            request.set_metadata("ontology", "bank/1")
            request.set_metadata("protocol", "semantic-query/1")
            request.body = json.dumps(
                {
                    "currency": self.currency,
                    "min_balance": self.min_balance,
                },
                ensure_ascii=False,
            )
            logging.info("send thread=%s body=%s", self.thread, request.body)
            await self.send(request)

            answer = await self.receive(timeout=10)
            if answer is None:
                print("timeout")
                logging.warning("timeout thread=%s", self.thread)
                self.exit_code = "timeout"
            else:
                performative = answer.get_metadata("performative")
                print(performative)
                print(answer.body)
                logging.info(
                    "answer thread=%s performative=%s body=%s",
                    answer.thread,
                    performative,
                    answer.body,
                )
                self.exit_code = performative

        async def on_end(self):
            await self.agent.stop()

    async def setup(self):
        self.thread = f"bank-query-{self.currency}-{self.min_balance}"
        response = Template()
        response.thread = self.thread
        self.request = self.RequestBehaviour(
            self.currency, self.min_balance, self.thread
        )
        self.add_behaviour(self.request, response)


def parse_args():
    currency = sys.argv[1].strip().upper() if len(sys.argv) > 1 else "BYN"
    try:
        min_balance = float(sys.argv[2]) if len(sys.argv) > 2 else 1000.0
    except ValueError:
        print("min_balance должен быть числом")
        raise SystemExit(2)
    return currency, min_balance


async def main():
    currency, min_balance = parse_args()
    query = QueryAgent("query@localhost", PASSWORD, port=5223)
    client = ClientAgent(
        "client@localhost", PASSWORD, currency, min_balance, port=5223
    )
    await query.start(auto_register=True)
    await client.start(auto_register=True)
    await client.request.join(timeout=15)
    await query.stop()


if __name__ == "__main__":
    # На этой машине порты 5222/5269 уже заняты Prosody, поэтому встроенный
    # XMPP-сервер запускается на свободных 5223/5270. Если Prosody остановлен,
    # этот блок можно убрать и оставить только spade.run(main(), ...).
    import spade.container as container
    from pyjabber.server_parameters import Parameters

    _real_server = container.Server

    def _server_on_free_ports(*args, **kwargs):
        return _real_server(
            Parameters(
                host="localhost",
                database_in_memory=True,
                client_port=5223,
                server_port=5270,
            )
        )

    container.Server = _server_on_free_ports
    spade.run(main(), embedded_xmpp_server=True)
