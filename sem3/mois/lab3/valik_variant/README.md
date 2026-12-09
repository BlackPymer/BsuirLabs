# Лабораторная работа №3. Вариант 26 — «Управление персоналом»

Продолжение ЛР1/ЛР2: та же предметная область и та же OWL/SCs-модель.
В ЛР3 реализована агентная обработка знаний в двух технологиях:

- **Semantic Web + SPADE** — два взаимодействующих XMPP-агента, RDFLib,
  два параметризованных SPARQL-запроса;
- **OSTIS** — SCP-программа, sc-агент, пользовательская команда, а также
  C++-агент (пункт 8*) с автоматическими тестами.

Отчёт в виде отдельного документа не требуется; все материалы, тексты,
результаты и инструкции находятся в этой папке.

## 1. Постановка задачи

**Информационная потребность.** Для заданного подразделения `D` и должности
`P` подобрать штатных сотрудников, которых можно назначить исполнителями, и
вернуть руководителя подразделения для согласования назначения.

**Входные параметры:**

| Параметр | Тип | Требование |
|---|---|---|
| `department` | экземпляр `Department` | существует в БД, является подразделением |
| `position` | экземпляр `Position` | существует в БД, является должностью |

**Дополнительное условие.** Сотрудник включается в результат, только если:

1. он является `StaffEmployee` (внешние совместители не подходят);
2. он занимает именно должность `P`;
3. его непосредственный руководитель (`hasSupervisor` /
   `nrel_has_supervisor`) совпадает с руководителем подразделения `D`.

Условие 3 одновременно исключает самого руководителя подразделения: у него
нет непосредственного руководителя.

**Ожидаемый результат:** руководитель подразделения и множество подходящих
сотрудников; для каждого сотрудника — ФИО, должность, руководитель.

**Особые случаи:**

| Случай | Ожидание |
|---|---|
| подходящие сотрудники есть | непустой результат, статус `ok` |
| корректные аргументы, сотрудников нет | пустой результат, статус `empty` |
| кандидаты есть, но исключены доп. условием | пустой результат + причина исключения |
| отсутствует обязательный аргумент | отказ (`refused` / неуспешное действие) |
| аргумент не того класса | отказ (`refused` / неуспешное действие) |
| повторный запрос | тот же результат, исходные знания не меняются |

## 2. Использованные материалы ЛР1/ЛР2 и дополнения ЛР3

Переиспользовано:

- OWL-онтология и данные ЛР1/ЛР2: 12 классов, объектные свойства, свойства
  данных, именованные экземпляры;
- 5 sc-шаблонов с фиксированной стратегией поиска из ЛР2;
- SPARQL-запросы 1 и 3 ЛР2 как основа Q1, запрос 1 ЛР2 как основа Q2;
- структура базы знаний OSTIS (классы, отношения, экземпляры, онтологии).

Добавлено в ЛР3 (согласованно в RDF и SCs):

| Сущность | Роль |
|---|---|
| `employee_fedorov` | второй штатный ML-разработчик, подчинён Сидорову |
| `employee_morozov` | штатный QA-инженер, подчинён Петровой (не руководителю отдела) |
| `contract_fedorov`, `contract_morozov` | трудовые договоры C-005, C-006 |

`employee_morozov` нужен, чтобы проверить дополнительное условие: он
подходит по подразделению, должности и классу, но исключается, потому что
его руководитель — не руководитель подразделения.

## 3. Два SPARQL-запроса

Полные тексты и таблицы результатов — `sparql/lab3_queries.txt`.
Контрольное отдельное выполнение (вне SPADE) — `sparql/execute_queries.py`;
его вывод сохранён в `results/sparql_control.txt`.

### Q1. Кандидаты в исполнители

Параметры `?department`, `?position` передаются через `initBindings`, без
конкатенации строк.

```sparql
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
```

### Q2. Руководитель подразделения

```sparql
SELECT ?head ?headName ?headPositionName
WHERE {
  ?head pm:isHeadOf ?department ;
        pm:fullName ?headName ;
        pm:holdsPosition ?headPosition .
  ?headPosition rdfs:label ?headPositionName .
  FILTER(LANG(?headPositionName) = "ru")
}
```

### Общий алгоритм

1. Проверить существование и класс `department`/`position`.
2. Выполнить Q2; если руководителя нет — пустой результат.
3. Выполнить Q1.
4. Для каждой строки Q1 применить дополнительное условие
   `supervisor == head`; исключить `employee == head`.
5. Сформировать `ok`/`empty`; при неверных параметрах — `refused`.

## 4. Два sc-шаблона и SCP-программа

Использованы шаблоны ЛР2:

| Шаблон | Что даёт |
|---|---|
| `@search_department_employees_template` | всех сотрудников подразделения |
| `@search_staff_employee_by_department_and_position_template` | штатных сотрудников на заданной должности |
| `@search_department_head_with_position_template` | руководителя подразделения и его должность |

SCP-программа `program_for_searching_department_executors` выполняет
структурный поиск напрямую операторами `searchSetStr5`/`searchElStr5`:

1. проверка класса `department`;
2. проверка класса `position`;
3. поиск руководителя по `nrel_is_head_of`;
4. поиск сотрудников по `nrel_works_in`;
5. перебор множества: `concept_staff_employee`, `nrel_holds_position`,
   `nrel_has_supervisor` → руководитель;
6. добавление подходящих в структуру `concept_employee`.

Соответствие этапов шаблонам и операторам — `scp/README.md`.

## 5. Таблица соответствия представлений

| Понятие | RDF/OWL | SCs |
|---|---|---|
| Организация | `pm:Organization` | `concept_organization` |
| Подразделение | `pm:Department` | `concept_department` |
| Сотрудник | `pm:Employee` | `concept_employee` |
| Штатный сотрудник | `pm:StaffEmployee` | `concept_staff_employee` |
| Внешний совместитель | `pm:ExternalPartTime` | `concept_external_part_time` |
| Должность | `pm:Position` | `concept_position` |
| Вакансия | `pm:Vacancy` | `concept_vacancy` |
| Кандидат | `pm:Candidate` | `concept_candidate` |
| Трудовой договор | `pm:EmploymentContract` | `concept_employment_contract` |
| Премия | `pm:Bonus` | `concept_bonus` |
| работает в | `pm:worksIn` | `nrel_works_in` |
| занимает должность | `pm:holdsPosition` | `nrel_holds_position` |
| возглавляет | `pm:isHeadOf` | `nrel_is_head_of` |
| имеет руководителя | `pm:hasSupervisor` | `nrel_has_supervisor` |
| имеет договор | `pm:hasContract` | `nrel_has_contract` |
| имеет вакансию | `pm:hasVacancy` | `nrel_has_vacancy` |
| претендует на | `pm:appliesFor` | `nrel_applies_for` |
| получает премию | `pm:receivesBonus` | `nrel_receives_bonus` |
| входит в организацию | `pm:departmentOf` / `pm:hasDepartment` | `nrel_has_department` |
| замещает | `pm:replaces` | `nrel_replaces` |

| Параметр | SPADE | OSTIS |
|---|---|---|
| подразделение | `request.department` (local name/URI) | `.._department`, `rrel_1` |
| должность | `request.position` | `.._position`, `rrel_2` |
| руководитель | `head.uri` | элемент `.._head` |
| сотрудники | `employees[].uri` | члены структуры `.._result` |
| результат | JSON `status` + `employees` | `nrel_result` действия |
| идентификаторы | `department_it`, `position_ml_developer`, … | те же системные идентификаторы |

**Явные и выведенные факты.** В ЛР3 не требуется reasoner: SPARQL использует
путь `rdf:type/rdfs:subClassOf*`, поэтому достаточно явных типов
`StaffEmployee`/`ExternalPartTime`; `isHeadOf`/`hasSupervisor` заданы явно.
В SCs классы и отношения также заданы явно. Дополнительное условие
реализовано алгоритмом, а не логическим выводом, поэтому обе технологии
работают на одном и том же наборе явных фактов. Производное
`worksInOrganization` из ЛР2 в ЛР3 не используется.

## 6. SPADE-реализация

### Архитектура

```
ClientAgent (OneShotBehaviour)
        │  request (JSON, thread)
        ▼
QueryAgent (CyclicBehaviour, Template)
        │  Q2 → Q1 → дополнительное условие
        ▼
inform / refuse / failure (JSON, тот же thread)
```

| Агент | JID | Поведение | Назначение |
|---|---|---|---|
| `QueryAgent` | `knowledge-server@localhost` | `CyclicBehaviour` | приём запросов, Q1/Q2, ответ |
| `ClientAgent` | `hr-client@localhost` | `OneShotBehaviour` | один запрос из консольной команды |

Протокол: `performative=request`, `ontology=personnel/1`,
`protocol=semantic-query/1`, `content-type=application/json`; ответ —
`inform`/`refuse`/`failure`. Клиент проверяет отправителя и `thread`;
тайм-аут — 10 с.

### Запуск

```sh
cd valik_variant/spade
python semantic_spade_agents.py department_it position_ml_developer
python semantic_spade_agents.py department_hr position_qa
python semantic_spade_agents.py department_it position_qa
python semantic_spade_agents.py organization_it_soft position_ml_developer
```

Пароль берётся из `SPADE_PASSWORD` (по умолчанию `password`), в коде не
хранится. Встроенный XMPP-сервер поднимается самим скриптом.

### Результаты SPADE

Журнал работы — `logs/spade.log`; ответ печатается в консоль.
Результаты предыдущего сценарного прогона сохранены в
`results/spade_scenarios.json` и `results/spade_messages.jsonl`.
Подробная таблица сценариев — `spade/README.md`.

## 7. OSTIS-реализация

### 7.1 SCP-программа

`program_for_searching_department_executors`:

- входы: `.._department`, `.._position`;
- выход: `.._result` — структура `concept_employee` (узлы и дуги
  `concept_employee -> сотрудник`/`руководитель`, чтобы результат
  отображался в sc-web);
- проверка классов, поиск руководителя, перебор сотрудников, проверка
  `nrel_has_supervisor`, формирование результата;
- неверный аргумент → результат не формируется; пустой результат →
  структура только с классом (и руководителем, если он есть).

Тестовые программы (`test_program_*`) вызывают основную программу с
фиксированными аргументами и сохраняют результат в маркер через
`nrel_result` для автоматической проверки.

### 7.2 sc-агент

`sc_agent_for_searching_department_executors`:

- первичное условие — `action_initiated`;
- условие — действие `action_search_department_executors` +
  `action_initiated` (аргументы не входят в условие, чтобы отсутствие
  аргумента обрабатывалось программой, а не приводило к «молчанию»);
- результат — `concept_employee`;
- реализация — `agent_program_…` + `program_…`.

Агентная программа получает действие и аргументы, вызывает основную
программу, ждёт `waitReturn`, проверяет `ifVarAssign` и завершает действие
успешно/неуспешно; результат связывается через `nrel_result`.

### 7.3 Пользовательские команды

- `ui_menu_for_searching_department_executors` → SCP-действие;
- `ui_menu_for_searching_department_executors_cpp` → C++-действие.

Обе — `ui_user_command_class_atom` + `ui_user_command_class_view_kb`, с
`ui_nrel_command_template`, где `ui_arg_1` → `rrel_1`, `ui_arg_2` →
`rrel_2`. Проверка — `ostis/test_ui_command.py`.

### 7.4 C++-агент (пункт 8*)

`SearchDepartmentExecutorsAgent` — `ScActionInitiatedAgent`, действие
`action_search_department_executors_cpp`, аргументы те же. Алгоритм
повторяет SCP-программу на C++ API (итераторы sc-памяти), без вызова SCP.

Классы действий SCP и C++ **разные**, поэтому одно действие не
обрабатывается двумя реализациями. Для каждой есть своя UI-команда.
Спецификация C++-агента — `scp/sc_agent_for_searching_department_executors_cpp.scs`.

8 Google Test-сценариев: непустой результат, пустой результат, отсев по
доп. условию, отсутствие руководителя, отсутствие аргументов, неверный
класс подразделения, неверный класс должности, повторный запрос. Все 8
проходят.

### 7.5 Запуск OSTIS

```sh
cd valik_variant/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
$APP/install/sc-machine/bin/sc-builder -i repo.path -o kb.bin --clear
# запуск sc-machine — см. ostis/README.md
$APP/interface/sc-web/.venv/bin/python test_scp.py --all
$APP/interface/sc-web/.venv/bin/python test_ui_command.py
```

Результаты: `results/scp_tests.json`, `results/ui_command.json`,
`results/ostis_run.log`. C++-часть: `problem-solver/run-cpp-agent.sh --check`.

## 8. Общие тестовые сценарии

| № | Сценарий | Ожидание | SPADE | OSTIS SCP / sc-агент | C++ |
|---|---|---|---|---|---|
| 1 | `department_it` + `position_ml_developer` | несколько подходящих | `ok`, Петрова + Фёдоров + Сидоров | success, те же 4 элемента | success, те же 4 |
| 2 | `department_hr` + `position_qa` | корректный пустой | `empty` | success, только руководитель Иванов | success, только руководитель |
| 3 | `department_it` + `position_qa` | кандидат исключён доп. условием | `empty`, `supervisor_mismatch` | success, только Сидоров | success, Морозов исключён |
| 4 | нет `position` | ошибка аргумента | `refused` | `action_finished_unsuccessfully` | `action_finished_with_error` |
| 5 | `organization_it_soft` вместо подразделения | неверный класс | `refused` | `action_finished_unsuccessfully` | `action_finished_with_error` |
| 6 | повтор сценария 1 | тот же результат | `ok`, тот же состав | `same_result=True` | результаты совпадают |

Дополнительно для SPADE:

- запрос с нарушенным `protocol` не маршрутизируется → клиент фиксирует
  `timeout` за 2.5 с;
- три запроса с разными `thread` отправлены без ожидания; получены три
  ответа, все сопоставлены по `thread` (3/3).

Сопоставление с отдельным выполнением:

- ответ SPADE сценария 1 совпадает с отдельным выполнением Q1/Q2
  (`sparql/lab3_queries.txt`);
- результат sc-агента совпадает с отдельным запуском SCP-программы
  (SCP-1/SCP-2), с прямым поиском по структуре sc-шаблонов 2/5/3
  (`test_scp.py --all`, блок `template_search`) и с результатом
  C++-агента;
- исходные знания не изменились: повторные запросы дают тот же состав,
  SCP удаляет только временные дуги множеств, C++ только читает память.

Пользовательский вызов:

- SPADE — консольная команда `semantic_spade_agents.py <department> <position>`
  (параметры передаются аргументами, ответ печатается в консоль);
- OSTIS — команды `ui_menu_for_searching_department_executors` и
  `ui_menu_for_searching_department_executors_cpp`, проверенные
  `test_ui_command.py` (сценарии 1 и 3 для каждой).

## 9. Сопоставление SPADE и OSTIS

| Аспект | SPADE | OSTIS |
|---|---|---|
| представление знаний | RDF-тройки, OWL-классы | SCs-конструкции, классы и роли |
| инициирование | входящее XMPP-сообщение, `Template` | событие `action_initiated`, спецификация sc-агента |
| передача параметров | JSON + `initBindings` | `rrel_1`/`rrel_2` действия |
| управление вычислением | Python-код, Q1/Q2, условие | SCP-операторы, переходы, перебор |
| асинхронность | XMPP, `CyclicBehaviour`, тайм-аут | событийная обработка действий sc-машиной |
| результат | JSON-таблица/список | sc-структура + `nrel_result` |
| ошибки | `refuse`/`failure`/`timeout` | `action_finished_unsuccessfully`/`with_error` |

Соответствие:

- сообщение-запрос SPADE ↔ инициированное действие OSTIS
  (`action_search_department_executors`);
- ответ SPADE (`inform` + JSON) ↔ результат действия (`nrel_result`);
- `thread` ↔ конкретное действие (у каждого действия свой адрес);
- `refuse`/`failure` ↔ неуспешное завершение действия.

Границы сопоставления: SPADE и OSTIS не обмениваются сообщениями
непосредственно; соответствие устанавливается на уровне постановки задачи,
параметров и результата. SPARQL возвращает таблицу, OSTIS — sc-структуру;
для сравнения состав приводится к одним и тем же системным идентификаторам.

Сравнение трёх сценариев:

1. **Непустой (IT + ML).** Обе технологии находят Петрову и Фёдорова и
   руководителя Сидорова. SPARQL делает это одним Q1 + Q2; SCP — перебором
   множества; C++ — итераторами. Состав совпадает.
2. **Пустой (HR + QA).** SPARQL Q1 пуст; OSTIS возвращает структуру с
   руководителем Ивановым и без исполнителей. Различие только в форме:
   SPARQL не хранит «руководителя» в пустом результате, OSTIS включает его
   в структуру как контекст.
3. **Исключение доп. условием (IT + QA).** Обе технологии исключают
   Морозова: его руководитель — Петрова, а не Сидоров. SPARQL делает это
   проверкой `supervisor != head`, SCP/C++ — поиском
   `nrel_has_supervisor` к найденному руководителю.

## 10. Вывод

В ЛР1/ЛР2 были построены модель предметной области и поисковые операции
(SPARQL и sc-шаблоны). В ЛР3 они превращены в агентную обработку знаний:
SPADE-агенты принимают параметры, асинхронно обмениваются сообщениями,
проверяют протокол и тайм-ауты; OSTIS sc-агент и C++-агент реагируют на
инициированные действия и формируют sc-структуру результата. Обе реализации
дают согласованный результат на общих сценариях, различаясь формой
представления и механизмом управления вычислением. Прямой обмен сообщениями
между SPADE и OSTIS в работе не требуется.

## 11. Состав поставки

```
valik_variant/
├── README.md                         # этот файл
├── rdf/personnel_management.rdf      # OWL/RDF-онтология + данные ЛР1/ЛР2/ЛР3
├── knowledge-base/personnel_management/
│   ├── concepts/ relations/ entities/ ontologies/
│   └── templates/                    # 5 sc-шаблонов ЛР2 + README
├── sparql/
│   ├── lab2_requests.txt             # запросы ЛР2 (исходные)
│   ├── lab3_queries.txt              # Q1/Q2 ЛР3, параметры, результаты
│   └── execute_queries.py            # контрольное выполнение Q1/Q2
├── spade/                            # semantic_spade_agents.py, data/, README
├── scp/                              # SCP-программа, sc-агент, UI, тесты
├── problem-solver/                   # C++-модуль, тесты, скрипты
├── ostis/                            # repo.path, конфигурация, скрипты проверки
├── results/                          # JSON/логи прогонов: spade_scenarios,
│                                     # spade_cli, scp_tests, ui_command,
│                                     # sparql_control, cpp_tests, ostis_run
└── logs/                             # журнал SPADE
```

## 12. Зависимости и воспроизводимость

| Компонент | Версия |
|---|---|
| Python | 3.12.3 |
| SPADE | 4.1.4 |
| RDFLib | 7.6.0 |
| pyjabber | 0.4.5 |
| ostis-example-app | 0.10.0, ревизия `48218b5` |
| sc-machine / sc-builder | 0.10.5 |
| py-sc-client | 0.4.0 |
| CMake | 3.28.3 |
| Conan | 2.32.0 |
| GCC | 13.3.0 |
| Google Test | 1.14.0 |

Порядок запуска:

1. SPADE: `spade/README.md` (встроенный XMPP-сервер, `SPADE_PASSWORD`).
2. OSTIS: `ostis/README.md` (сборка `kb.bin`, запуск sc-machine, тесты).
3. C++: `problem-solver/README.md` (`conan install`, CMake, ctest,
   `run-cpp-agent.sh --check`).
