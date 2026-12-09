# SPADE-реализация ЛР3 (вариант 26)

Два агента SPADE по образцу раздела 8.10 методички: `QueryAgent` хранит
RDF-граф и выполняет два параметризованных SPARQL-запроса, `ClientAgent`
отправляет параметры задачи и печатает ответ. Встроенный XMPP-сервер
поднимается самим скриптом.

Задача: для заданного подразделения и должности подобрать штатных
сотрудников, которых можно назначить исполнителями, и вернуть
руководителя подразделения для согласования. Дополнительное условие:
непосредственным руководителем сотрудника должен быть руководитель этого
подразделения; сам руководитель из выборки исключается.

## Файлы

| Файл | Назначение |
|---|---|
| `semantic_spade_agents.py` | агенты, SPARQL-запросы, проверка аргументов |
| `data/personnel_management.ttl` | RDF-данные предметной области (Turtle-копия `../rdf/personnel_management.rdf`) |
| `requirements.txt` | зависимости: SPADE 4.1.4, RDFLib 7.6.0 |

## Запуск

```sh
cd lab3/valik_variant/spade
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python semantic_spade_agents.py department_it position_ml_developer
```

Аргументы необязательны; по умолчанию используются
`department_it` и `position_ml_developer`.

Пароль агентов берётся из `SPADE_PASSWORD` (по умолчанию `password`).
В исходном коде пароль не хранится.

## Сценарии

| Запуск | Ожидание |
|---|---|
| `department_it position_ml_developer` | `ok`, Петрова, Фёдоров, руководитель Сидоров |
| `department_hr position_qa` | `empty` |
| `department_it position_qa` | `empty`: Морозов исключён по руководителю |
| `department_it ""` | `refuse`: должность не найдена |
| `organization_it_soft position_ml_developer` | `refuse`: не подразделение |
| `department_it position_ceo` | `refuse`: должность не найдена |
| повтор первого запуска | тот же `ok`-результат |

## Протокол

| Поле | Значение |
|---|---|
| JID сервера | `knowledge-server@localhost` |
| JID клиента | `hr-client@localhost` |
| performative запроса | `request` |
| performative ответа | `inform` (ok/empty), `refuse`, `failure` |
| ontology | `personnel/1` |
| protocol | `semantic-query/1` |
| thread | `personnel-query-<department>-<position>` |
| тело запроса | `{"department": "department_it", "position": "position_ml_developer"}` |
| тело ответа | JSON со статусом, руководителем, сотрудниками и исключёнными |

Клиент проверяет отправителя и `thread`, ждёт ответ 10 секунд. Сервер
принимает запросы в `CyclicBehaviour`, клиент отправляет один запрос в
`OneShotBehaviour` и завершается.

## Порты

На этой машине порты `5222`/`5269` заняты Prosody, поэтому внизу
`semantic_spade_agents.py` есть небольшой блок, запускающий встроенный
XMPP-сервер на `5223`/`5270`. Если Prosody остановлен, блок можно убрать
и оставить только `spade.run(main(), embedded_xmpp_server=True)`.

## Результаты

Журнал работы пишется в `logs/spade.log`. Результаты предыдущего
сценарного прогона сохранены в `../results/`; их можно воспроизвести
запусками из таблицы выше.
