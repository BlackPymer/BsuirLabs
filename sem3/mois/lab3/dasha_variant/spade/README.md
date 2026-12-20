# SPADE-реализация ЛР3 (вариант «Система управления закупками»)

Два агента SPADE по образцу раздела 8.10 методички: `QueryAgent` хранит
RDF-граф и выполняет два параметризованных SPARQL-запроса, `ClientAgent`
отправляет параметры задачи и печатает ответ. Встроенный XMPP-сервер
поднимается самим скриптом.

Задача: для заданного подразделения и категории товаров подобрать
поставщиков, которых можно привлечь исполнителями по закупке, и вернуть
сотрудника, ответственного за согласование заявок подразделения.
Дополнительное условие: поставщик должен быть локальным и иметь хотя бы
один товар требуемой категории с положительным остатком.

## Файлы

| Файл | Назначение |
|---|---|
| `semantic_spade_agents.py` | агенты, SPARQL-запросы, проверка аргументов |
| `data/procurement_management.ttl` | RDF-данные предметной области (Turtle-копия `лр1_09.26.owl` с тестовыми данными) |
| `sparql_requests.txt` | используемые параметризованные SPARQL-запросы |
| `example_output.json` | пример ответа с блоком `relations` |
| `requirements.txt` | зависимости: SPADE 4.1.4, RDFLib 7.6.0 |

## Запуск

```sh
cd lab3/dasha_variant/spade
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python semantic_spade_agents.py Department_IT Category_IT_Equipment
```

Аргументы необязательны; по умолчанию используются
`Department_IT` и `Category_IT_Equipment`.

Пароль агентов берётся из `SPADE_PASSWORD` (по умолчанию `password`).
В исходном коде пароль не хранится.

## Данные

`data/procurement_management.ttl` получен из `лр1_09.26.owl` и дополнен
согласованными тестовыми данными: категориями `Category_Office_Supplies`
и `Category_Network_Equipment`, товарами, поставщиками, подразделением
`Department_HR`, сотрудниками и связями `approvedBy` у заявок. Исходный
OWL-файл не изменялся.

## Сценарии

| Запуск | Ожидание |
|---|---|
| `Department_IT Category_IT_Equipment` | `ok`: «Технопарк», «ЛогистикПлюс», согласующий Сидоров; GlobalTech исключён |
| `Department_Logistics Category_Office_Supplies` | `ok`: «ОфисПро», согласующий Петрова; «Офисный мир» исключён (нет на складе) |
| `Department_IT Category_Network_Equipment` | `empty`: единственный поставщик иностранный |
| `Department_HR Category_IT_Equipment` | `empty`: у подразделения нет согласующего |
| `Department_IT Category_Unknown` | `refuse`: категория не найдена |
| `Employee_Ivanov Category_IT_Equipment` | `refuse`: не подразделение |
| `Department_IT Product_Laptop_Lenovo` | `refuse`: не категория |
| `Department_IT ""` | `refuse`: пустой параметр |
| повтор первого запуска | тот же `ok`-результат |

## Протокол

| Поле | Значение |
|---|---|
| JID сервера | `knowledge-server@localhost` |
| JID клиента | `procurement-client@localhost` |
| performative запроса | `request` |
| performative ответа | `inform` (ok/empty), `refuse`, `failure` |
| ontology | `procurement/1` |
| protocol | `semantic-query/1` |
| thread | `procurement-query-<department>-<category>` |
| тело запроса | `{"department": "Department_IT", "category": "Category_IT_Equipment"}` |
| тело ответа | JSON со статусом, согласующим, поставщиками и исключёнными |

Клиент проверяет отправителя и `thread`, ждёт ответ 10 секунд. Сервер
принимает запросы в `CyclicBehaviour`, клиент отправляет один запрос в
`OneShotBehaviour` и завершается.

## Порты

На этой машине порты `5222`/`5269` заняты Prosody, поэтому внизу
`semantic_spade_agents.py` есть блок, запускающий встроенный
XMPP-сервер на `5223`/`5270`.

## Связи в выходных данных

Чтобы результат был не просто набором сущностей, в JSON добавлен блок
`relations` — связи между объектами результата:

| subject | predicate | object |
|---|---|---|
| согласующий сотрудник | `pm:belongsToDepartment` | подразделение |
| заявка | `pm:approvedBy` | согласующий сотрудник |
| товар | `pm:hasSupplier` | поставщик |
| товар | `pm:belongsToCategory` | категория |
| товар | `pm:quantity` | остаток (литерал) |

Кроме того, у поставщика появились поля `category`/`categoryName`, у товара —
`supplier`/`category`/`categoryName`, у согласующего — `department`/
`departmentName`/`request`. Эти поля дублируют связи в удобной для чтения
форме; блок `relations` соответствует рёбрам RDF-графа и отношениям
`nrel_supplies`, `nrel_quantity`, `nrel_product_category` в OSTIS-модели.

## Результаты

Журнал работы пишется в `logs/spade.log`. Ответы содержат URI и названия
поставщиков, товары категории с остатками, согласующего сотрудника и
причины исключения кандидатов (`foreign_supplier`, `out_of_stock`,
`department_has_no_approver`).
