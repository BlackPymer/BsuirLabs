# SPADE-часть лабораторной работы №3 (вариант «Банк»)

Реализация по образцу примера из методички (раздел 8.10): два агента,
`QueryAgent` и `ClientAgent`, один файл `semantic_spade_agents.py`,
встроенный XMPP-сервер SPADE.

## Файлы

| Файл | Назначение |
|---|---|
| `semantic_spade_agents.py` | агент обработки знаний `QueryAgent` и агент-клиент `ClientAgent` |
| `data/bank.ttl` | RDF-данные предметной области (Turtle) |
| `sparql_requests.txt` | два параметризованных SPARQL-запроса, используемых агентами |
| `sparql_responses.txt` | контрольные ответы для тестовых запусков |
| `requirements.txt` | зависимости: SPADE 4.1.4, RDFLib 7.6.0 |

## Запуск

```sh
cd lab3/spade
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# аргументы: валюта и минимальный остаток
python semantic_spade_agents.py BYN 1000
python semantic_spade_agents.py BYN 10000
python semantic_spade_agents.py USD 100
python semantic_spade_agents.py EUR 1000
```

Пароль агентов берётся из переменной окружения `SPADE_PASSWORD`
(по умолчанию `password`), в исходном коде пароль не хранится.

Встроенный XMPP-сервер поднимается самим скриптом, отдельный
`spade run` не нужен.

## Что делает система

1. `ClientAgent` отправляет `QueryAgent` JSON с параметрами
   `currency` и `min_balance` (OneShotBehaviour).
2. `QueryAgent` циклически принимает запросы (CyclicBehaviour),
   проверяет параметры и выполняет два SPARQL-запроса:
   - Q1 — клиенты и счета в заданной валюте;
   - Q2 — счета с остатком не ниже `min_balance`.
3. Результаты соединяются по URI счёта; дополнительное условие —
   статус счёта должен быть `Active`.
4. `QueryAgent` отвечает JSON, `ClientAgent` печатает ответ и завершается.

## Протокол

| Поле | Значение |
|---|---|
| performative запроса | `request` |
| performative успешного ответа | `inform` |
| performative отказа | `refuse` (некорректные параметры) |
| performative ошибки | `failure` (внутренняя ошибка) |
| ontology | `bank/1` |
| protocol | `semantic-query/1` |
| thread | `bank-query-<currency>-<min_balance>` |
| тело запроса | `{"currency": "BYN", "min_balance": 1000.0}` |
| тело ответа | `{"currency": ..., "min_balance": ..., "clients": [...]}` |

## Порты

На этой машине порты `5222`/`5269` заняты Prosody, поэтому внизу
`semantic_spade_agents.py` есть небольшой блок, запускающий встроенный
XMPP-сервер на `5223`/`5270`. Если Prosody остановлен, блок можно убрать
и оставить только `spade.run(main(), embedded_xmpp_server=True)`.
