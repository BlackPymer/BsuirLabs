# SPADE-реализация ЛР3 (вариант 26)

Агентная система на Python/SPADE для задачи «подобрать исполнителей в
подразделении на заданной должности и согласовать с руководителем».
Используется RDF/OWL-онтология ЛР1/ЛР2 с дополнениями ЛР3:
`../rdf/personnel_management.rdf`.

## Версии и зависимости

| Компонент | Версия |
|---|---|
| Python | 3.12.3 |
| SPADE | 4.1.4 |
| RDFLib | 7.6.0 |
| pyjabber (встроенный XMPP-сервер) | 0.4.5 |
| slixmpp-multiplatform | 1.12.0 |

Полный список — `requirements.txt`. Виртуальное окружение можно
переиспользовать из `../../spade/.venv` (в нём уже установлены нужные
пакеты) либо создать своё:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Файлы

| Файл | Назначение |
|---|---|
| `main.py` | агенты, сценарии, консольный клиент, запуск |
| `queries.py` | Q1/Q2, проверка аргументов, дополнительное условие |
| `PROTOCOL.md` | протокол сообщений, статусы, обработка ошибок |
| `requirements.txt` | зависимости |
| `.env`, `.env.example` | JID, порты, пароль (пароль вне кода) |
| `../results/spade_scenarios.json` | результаты сценарного прогона |
| `../results/spade_messages.jsonl` | журнал сообщений |
| `../logs/spade.log` | журнал работы |

## Запуск

```sh
cd valik_variant/spade
../../spade/.venv/bin/python main.py              # сервер + все сценарии
../../spade/.venv/bin/python main.py --mode cli   # сервер + консольный клиент
../../spade/.venv/bin/python main.py --mode both  # сценарии, затем консоль
../../spade/.venv/bin/python main.py --mode server
```

Встроенный XMPP-сервер SPADE поднимается на `localhost:5270`, клиенты
подключаются к `localhost:5223`. Порты можно изменить в `.env`.
`auto_register=True` создаёт учётные записи агентов при старте.

Консольный клиент — пользовательский способ вызова: он запрашивает
подразделение и должность, отправляет запрос, проверяет отправителя и
`thread`, печатает статус, руководителя, исполнителей и исключённых.

Протокол: `performative=request`, `ontology=personnel/1`,
`protocol=semantic-query/1`, `content-type=application/json`; ответ —
`inform`/`refuse`/`failure`. Клиент проверяет отправителя и `thread`;
тайм-аут — 10 с (для теста — 2.5 с). Подробно — `PROTOCOL.md`.

Условия завершения:

| Агент | Поведение | Завершение |
|---|---|---|
| `KnowledgeServerAgent` | `CyclicBehaviour` | по `server.stop()` после клиентов |
| `ScenarioClientAgent` | `OneShotBehaviour` | после последнего сценария |
| `InteractiveClientAgent` | `CyclicBehaviour` | пустой ввод, EOF или `stop()` |

## Сценарии

| № | Сценарий | Ожидание | Факт |
|---|---|---|---|
| S1 | `department_it` + `position_ml_developer` | ok, 2 сотрудника + руководитель | ok, Петрова, Фёдоров, Сидоров |
| S2 | `department_hr` + `position_qa` | empty | empty |
| S3 | `department_it` + `position_qa` | empty: Морозов исключён по руководителю | empty, `supervisor_mismatch` |
| S4 | нет `position` | refuse | refused |
| S5 | `organization_it_soft` вместо подразделения | refuse | refused |
| S6 | повтор S1 с другим `thread` | тот же ok-результат | ok, тот же состав |
| S7 | `position_ceo` | refuse: должность не найдена | refused |
| T | запрос с `protocol=semantic-query/2` | timeout | timeout за 2.5 с |
| P | 3 запроса с разными `thread` без ожидания | 3 ответа сопоставлены по `thread` | 3/3, все `thread` совпали |

Итоговая сводка из `../results/spade_scenarios.json`:

```json
{
  "total": 7,
  "ok": 2,
  "empty": 2,
  "refused": 3,
  "timeout_ok": true,
  "parallel_threads_ok": true
}
```

## Соответствие SPARQL-запросам ЛР2

- Q1 — параметризованный вариант запросов 1 и 3 ЛР2 (сотрудники,
  подразделение, должность, необязательный руководитель).
- Q2 — выделенный запрос руководителя подразделения на основе запроса 1 ЛР2.
- Дополнительное условие (`supervisor == head`) реализовано в Python после
  выполнения запросов; оно же исключает руководителя.
- Тексты запросов и таблицы результатов — `../sparql/lab3_queries.txt`.

## Журнал и результаты

После прогона сохраняются:

- `../results/spade_scenarios.json` — запросы, `thread`, ответы, задержки,
  проверки `thread_ok`/`sender_ok`;
- `../results/spade_messages.jsonl` — сырые сообщения;
- `../logs/spade.log` — события сервера и клиентов.

Пароль в исходном коде отсутствует: `main.py` читает `SPADE_PASSWORD` из
окружения/`.env` и завершается с ошибкой, если переменная не задана.
