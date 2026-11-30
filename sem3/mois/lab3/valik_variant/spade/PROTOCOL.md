# Протокол взаимодействия агентов SPADE

## Участники

| Агент | JID (по умолчанию) | Роль |
|---|---|---|
| `KnowledgeServerAgent` | `knowledge-server@localhost` | обработка знаний |
| `InteractiveClientAgent` | `hr-client@localhost` | консольный пользовательский вызов |
| `ScenarioClientAgent` | `scenario-client@localhost` | автоматический прогон сценариев |

JID, пароль и порты задаются в `.env` (переменные `SPADE_*`), в исходном коде
пароля нет.

## Транспорт и маршрутизация

Сообщения передаются через XMPP (SPADE 4.1.4, встроенный pyjabber-сервер).
Сервер принимает только сообщения, удовлетворяющие `Template`:

| Поле | Значение запроса | Значение ответа |
|---|---|---|
| `performative` | `request` | `inform` / `refuse` / `failure` |
| `ontology` | `personnel/1` | `personnel/1` |
| `protocol` | `semantic-query/1` | `semantic-query/1` |
| `content-type` | `application/json` | `application/json` |

Клиент проверяет, что ответ пришёл от `knowledge-server@localhost`
(сравнение JID без ресурса), и что `thread` ответа совпадает с `thread`
запроса. Ответ с чужим `thread` игнорируется.

## Тело запроса

```json
{
  "department": "department_it",
  "position": "position_ml_developer"
}
```

Поля обязательны, должны быть непустыми строками. Допускается local name
(`department_it`) или полный URI
(`http://mois.bguir.by/ontology/personnel-management#department_it`).

## Тело ответа

```json
{
  "status": "ok",
  "message": "Найдено сотрудников: 2",
  "request": {
    "department": "department_it",
    "position": "position_ml_developer"
  },
  "head": {
    "uri": "employee_sidorov",
    "name": "Сидоров Пётр Алексеевич",
    "position": "Руководитель отдела разработки"
  },
  "employees": [
    {
      "uri": "employee_petrova",
      "name": "Петрова Анна Сергеевна",
      "position": "ML-разработчик",
      "supervisor": "employee_sidorov"
    }
  ],
  "excluded": [
    {
      "uri": "employee_morozov",
      "name": "Морозов Артём Сергеевич",
      "position": "QA-инженер",
      "reason": "supervisor_mismatch",
      "supervisor": "employee_petrova"
    }
  ]
}
```

## Статусы и performative

| `status` | `performative` | Смысл |
|---|---|---|
| `ok` | `inform` | есть хотя бы один подходящий сотрудник |
| `empty` | `inform` | корректный запрос, подходящих сотрудников нет |
| `refused` | `refuse` | отсутствует/некорректен параметр |
| `error` | `failure` | внутренняя ошибка обработки |
| `timeout` | — (на клиенте) | ответ не получен за `SPADE_TIMEOUT` секунд |

Причины исключения (`excluded[].reason`): `is_department_head`,
`supervisor_mismatch`, `department_has_no_head`.

## Последовательность

1. Клиент формирует JSON, ставит `thread` (например,
   `scenario-s1-1730000000000`), метаданные запроса и отправляет сообщение
   на JID сервера.
2. Сервер принимает сообщение, проверяет JSON и параметры, выполняет Q1 и Q2,
   применяет дополнительное условие, формирует ответ.
3. Сервер копирует `thread` запроса в ответ, ставит `performative` по статусу
   и отправляет ответ отправителю.
4. Клиент ждёт ответ не дольше `SPADE_TIMEOUT`; при тайм-ауте фиксирует
   `timeout`, а не «пустой результат».
5. При несовпадении `thread` или отправителя клиент не принимает ответ.

## Ошибки

- Неразборчивый JSON или не объект → `refuse` с текстом ошибки.
- Нет `department` или `position` → `refuse`.
- Параметр не найден в RDF → `refuse`.
- Параметр найден, но не является `Department`/`Position` → `refuse`.
- Исключение при выполнении запроса → `failure`, в журнал пишется traceback.

## Журналирование

- `../logs/spade.log` — события сервера и клиентов.
- `../results/spade_messages.jsonl` — все отправленные/полученные сообщения
  (направление, JID, thread, метаданные, тело).
- `../results/spade_scenarios.json` — результаты сценарного прогона.
