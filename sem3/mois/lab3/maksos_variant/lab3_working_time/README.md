# Лабораторная работа №3 — «Учёт рабочего времени»

Продолжение ЛР1/ЛР2: та же предметная область и та же OWL/SCs-модель.
В ЛР3 реализована агентная обработка знаний в двух технологиях:

- **Semantic Web + SPADE** — один файл с двумя взаимодействующими
  XMPP-агентами (`QueryAgent`, `ClientAgent`), RDFLib и двумя
  параметризованными SPARQL-запросами;
- **OSTIS** — SCP-программа, sc-агент, пользовательские команды, а также
  C++-агент (пункт 8*) с автоматическими тестами.

Все материалы, тексты запросов, результаты и инструкции находятся в этой
папке.

## 1. Постановка задачи

**Информационная потребность.** Для заданного отдела `D` и должности `P`
подобрать сотрудников отдела на указанной должности с проверкой наличия
привязанного графика работы.

**Входные параметры:**

| Параметр | Тип | Требование |
|---|---|---|
| `department` | экземпляр `wt:Отдел` | существует, является отделом |
| `position` | экземпляр `wt:Должность` | существует, является должностью |

**Дополнительное условие.** Сотрудник включается в результат, только если:

1. он является `wt:Сотрудник` (с учётом подклассов);
2. связан с отделом через `wt:работает_в` и занимает должность через
   `wt:занимает_должность`;
3. имеет привязанный график работы (`wt:имеет_график`); при отсутствии
   графика кандидат исключается с причиной `missing_schedule`.

**Ожидаемый результат:** список сотрудников с графиком работы; для каждого
— URI, ФИО, должность, URI и название графика; список исключённых.

**Особые случаи:**

| Случай | Ожидание |
|---|---|
| подходящие сотрудники есть | непустой результат, статус `ok` |
| корректные аргументы, сотрудников нет | пустой результат, статус `empty` |
| кандидаты есть, но исключены условием | пустой/частичный результат + причина |
| отсутствует обязательный аргумент | отказ (`refused` / неуспешное действие) |
| аргумент не того класса | отказ (`refused` / неуспешное действие) |
| повторный запрос | тот же результат, знания не меняются |

## 2. Использованные материалы ЛР1/ЛР2 и дополнения ЛР3

Переиспользовано:

- OWL-онтология и данные ЛР1/ЛР2 (`rdf/working_time.rdf`);
- 5 sc-шаблонов с фиксированной стратегией поиска из ЛР2;
- SPARQL-запросы ЛР2: Q1 выделен из запроса 1 ЛР2, Q2 — из части про
  график; ASK-проверка типов используется для валидации аргументов;
- структура базы знаний OSTIS: классы, отношения, экземпляры, онтологии.

Добавлено в ЛР3 (согласованно в RDF и SCs):

| Сущность | Роль |
|---|---|
| `Тестировщик` / `tester` | должность без сотрудников — сценарий пустого результата |
| `Соколов_СС` / `sokolov_ss` | сотрудник отдела на должности программист без графика — проверка дополнительного условия `missing_schedule` |

## 3. Два SPARQL-запроса

Полные тексты и результаты — `sparql/lab3_queries.txt`. Контрольное
отдельное выполнение — `sparql/execute_queries.py` (запуск из окружения
SPADE), вывод сохранён в `results/sparql_control.txt`.

### Q1. Сотрудники отдела на заданной должности

Параметры `?department`, `?position` передаются через `initBindings`, без
конкатенации строк.

```sparql
SELECT ?employee ?employeeLabel ?positionLabel
WHERE {
  ?employee rdf:type/rdfs:subClassOf* wt:Сотрудник ;
            wt:работает_в ?department ;
            wt:занимает_должность ?position .
  OPTIONAL { ?employee rdfs:label ?employeeLabel . }
  OPTIONAL { ?position rdfs:label ?positionLabel . }
}
```

### Q2. График работы сотрудника

```sparql
SELECT ?schedule ?scheduleLabel
WHERE {
  ?employee wt:имеет_график ?schedule .
  OPTIONAL { ?schedule rdfs:label ?scheduleLabel . }
}
```

### Общий алгоритм

1. Проверить существование и класс `department`/`position`.
2. Выполнить Q1.
3. Для каждого сотрудника выполнить Q2.
4. Если графика нет — исключить (`missing_schedule`); иначе включить.
5. Сформировать `ok`/`empty`; при неверных параметрах — `refused`.

## 4. sc-шаблоны и SCP-программа

Использованы шаблоны ЛР2:

| Шаблон | Что даёт |
|---|---|
| `@search_department_employees_template` | сотрудников отдела |
| `@search_employee_by_department_and_position_template` | сотрудников на заданной должности |
| `@search_employee_characteristics_template` | должность и график сотрудника |

SCP-программа `program_for_searching_working_time_records` выполняет
структурный поиск операторами `searchSetStr5`/`searchElStr5`, проверяет
класс сотрудника, должность и наличие графика, а в результирующую структуру
включает не только узлы, но и **дуги принадлежности классам**:

- `concept_employee -> сотрудник`;
- `concept_schedule -> график` (узел `concept_schedule` и дуга добавляются
  один раз, график не дублируется).

Это делает результат в sc-web связным графом, а не набором изолированных
узлов. C++-агент формирует такие же связи.

## 5. Таблица соответствия представлений

| Понятие | RDF/OWL | SCs |
|---|---|---|
| Отдел | `wt:Отдел` | `concept_department` |
| Должность | `wt:Должность` | `concept_position` |
| Сотрудник | `wt:Сотрудник` | `concept_employee` |
| Штатный сотрудник | `wt:ШтатныйСотрудник` | `concept_staff_employee` |
| Специалист | `wt:Специалист` | `concept_specialist` |
| График работы | `wt:ГрафикРаботы` | `concept_schedule` |
| Табель | `wt:Табель` | `concept_timesheet` |
| Рабочий день | `wt:РабочийДень` | `concept_working_day` |
| Отметка | `wt:Отметка` | `concept_mark` |
| работает в | `wt:работает_в` | `nrel_works_in` |
| занимает должность | `wt:занимает_должность` | `nrel_has_position` |
| имеет график | `wt:имеет_график` | `nrel_has_schedule` |
| относится к табелю | `wt:относится_к_табелю` | `nrel_relates_to_timesheet` |
| имеет отметку | `wt:имеет_отметку` | `nrel_has_mark` |

| Параметр | SPADE | OSTIS |
|---|---|---|
| отдел | `department` (local name/URI) | `.._department`, `rrel_1` |
| должность | `position` | `.._position`, `rrel_2` |
| сотрудники | `employees[].uri` | члены структуры `.._result` |
| график | `employees[].schedule` | `.._schedule` + `concept_schedule` |
| результат | JSON `status` + `employees` | `nrel_result` действия |
| идентификаторы | `Отдел_Разработки`, `Программист`, … | те же системные идентификаторы |

**Явные и выведенные факты.** Reasoner не требуется: SPARQL использует путь
`rdf:type/rdfs:subClassOf*`, поэтому достаточно явных типов; в SCs классы и
отношения заданы явно. Дополнительное условие реализовано алгоритмом.

## 6. SPADE-реализация

Один файл `spade/semantic_spade_agents.py` (по образцу раздела 8.10
методички и варианта valik):

```
ClientAgent (OneShotBehaviour)
        │  request (JSON, thread)
        ▼
QueryAgent (CyclicBehaviour, Template)
        │  Q1 → Q2 → дополнительное условие
        ▼
inform / refuse / failure (JSON, тот же thread)
```

| Агент | JID | Поведение | Назначение |
|---|---|---|---|
| `QueryAgent` | `knowledge-server@localhost` | `CyclicBehaviour` | приём запроса, Q1/Q2, ответ |
| `ClientAgent` | `wt-client@localhost` | `OneShotBehaviour` | один запрос, печать ответа |

Протокол: `performative=request`, `ontology=workingtime/1`,
`protocol=semantic-query/1`, `content-type=application/json`; ответ —
`inform`/`refuse`/`failure`. Клиент проверяет отправителя и `thread`,
тайм-аут 10 с. Пароль — из `SPADE_PASSWORD` (по умолчанию `password`).

Запуск:

```sh
cd lab3/maksos_variant/lab3_working_time/spade
python semantic_spade_agents.py Отдел_Разработки Программист
```

Результаты консольного прогона — `results/spade_cli.txt`, журнал —
`spade/logs/spade.log`. Сценарий 1: `ok`, 3 сотрудника; Соколов исключён
(`missing_schedule`); сценарий 2 (`Тестировщик`) — `empty`; неверные
аргументы — `refuse`.

## 7. OSTIS-реализация

### 7.1 SCP-программа

`program_for_searching_working_time_records`:

- входы: `.._department`, `.._position`; выход: `.._result`;
- проверка классов, поиск сотрудников, проверка должности и графика;
- в результат включаются узлы сотрудников/графика, класс `concept_employee`
  и дуги `concept_employee -> сотрудник`, `concept_schedule -> график`;
- неверный аргумент → результат не формируется; пустой результат → структура
  только с `concept_employee`.

### 7.2 sc-агент

`sc_agent_for_searching_working_time_records`:

- первичное условие — `action_initiated`;
- условие — действие `action_search_working_time_records` +
  `action_initiated`;
- результат — `concept_employee`;
- реализация — `agent_program_…` + `program_…`, вызов основной программы и
  связывание результата через `nrel_result`.

### 7.3 Пользовательские команды

- `ui_menu_for_searching_working_time_records` → SCP-действие;
- `ui_menu_for_searching_working_time_records_cpp` → C++-действие.

Обе — `ui_user_command_class_atom` + `ui_user_command_class_view_kb` с
`ui_nrel_command_template` (`ui_arg_1` → `rrel_1`, `ui_arg_2` → `rrel_2`).

### 7.4 C++-агент (пункт 8*)

`SearchWorkingTimeRecordsAgent` — `ScActionInitiatedAgent`, действие
`action_search_working_time_records_cpp`, аргументы те же. Алгоритм повторяет
SCP-программу на C++ API; в результат также включаются дуги
`concept_employee -> сотрудник` и `concept_schedule -> график`.

7 Google Test-сценариев: непустой результат, пустой результат, отсев без
графика, отсутствие аргументов, неверный класс отдела, неверный класс
должности, повторный запрос; проверяется наличие дуг классов. Все 7 проходят.

### 7.5 Запуск OSTIS

```sh
cd lab3/maksos_variant/lab3_working_time/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
$APP/install/sc-machine/bin/sc-builder -i repo.path -o kb.bin --clear
# запуск sc-machine — см. ostis/README.md
$APP/interface/sc-web/.venv/bin/python test_scp.py --all
$APP/interface/sc-web/.venv/bin/python test_ui_command.py
```

Результаты: `results/scp_tests.json`, `results/ui_command.json`,
`results/ostis_run.log`, `results/cpp_tests.txt`,
`results/cpp_agent_check.txt`.

## 8. Общие тестовые сценарии

| № | Сценарий | Ожидание | SPADE | OSTIS SCP / sc-агент | C++ |
|---|---|---|---|---|---|
| 1 | `Отдел_Разработки` + `Программист` | несколько подходящих, часть исключена | `ok`: 3 сотрудника, Соколов `missing_schedule` | success: сотрудник, график работы, 3 сотрудника, График 5/2 | success: те же узлы и дуги классов |
| 2 | `Отдел_Разработки` + `Тестировщик` | корректный пустой | `empty` | success: только `сотрудник` | success: только `сотрудник` |
| 3 | `График_5_2` вместо отдела | неверный класс | `refused` | `action_finished_unsuccessfully` | `action_finished_with_error` |
| 4 | нет `position` | ошибка аргумента | `refused` | `action_finished_unsuccessfully` | `action_finished_with_error` |
| 5 | неверный класс должности (`График_5_2`) | ошибка аргумента | `refused` | `action_finished_unsuccessfully` | `action_finished_with_error` |
| 6 | повтор сценария 1 | тот же результат | тот же `ok` | `same_result=True` | результаты совпадают |

Дополнительно:

- SCP-1/SCP-2/SCP-3 проверяют SCP-программу отдельно; sc-агент проверяется
  шестью сценариями; прямой поиск по шаблонам даёт 3 сотрудников и 2
  рабочих дня;
- исходные знания не изменяются: повторные запросы дают тот же состав, SCP
  удаляет только временные дуги множеств, C++ только читает память;
- пользовательский вызов: SPADE — консольная команда с аргументами, OSTIS —
  две UI-команды (проверены `test_ui_command.py`).

## 9. Сопоставление SPADE и OSTIS

| Аспект | SPADE | OSTIS |
|---|---|---|
| знания | RDF-тройки, OWL-классы | SCs-конструкции, классы и роли |
| инициирование | XMPP-сообщение, `Template` | `action_initiated`, спецификация sc-агента |
| параметры | JSON + `initBindings` | `rrel_1`/`rrel_2` действия |
| вычисление | Python, Q1/Q2, условие | SCP-операторы, переходы, перебор |
| асинхронность | XMPP, `CyclicBehaviour` | событийная обработка действий |
| результат | JSON | sc-структура + `nrel_result` |
| ошибки | `refuse`/`failure`/`timeout` | `action_finished_unsuccessfully`/`with_error` |

Соответствие: запрос SPADE ↔ действие OSTIS
(`action_search_working_time_records`); ответ JSON ↔ `nrel_result`;
`thread` ↔ адрес конкретного действия; `refuse`/`failure` ↔ неуспешное
завершение. Прямого обмена сообщениями между SPADE и OSTIS нет.

Сравнение трёх сценариев:

1. **Непустой (Отдел_Разработки + Программист).** Обе технологии находят
   Иванова, Петрова, Сидорову и график 5/2; Соколов исключён из-за
   отсутствия графика. SPARQL делает это Q1 + Q2, SCP — перебором, C++ —
   итераторами. Состав совпадает.
2. **Пустой (Отдел_Разработки + Тестировщик).** SPARQL Q1 пуст; OSTIS
   возвращает структуру с `concept_employee` без сотрудников.
3. **Исключение доп. условием (Соколов без графика).** SPARQL Q2 не находит
   график, OSTIS не проходит `nrel_has_schedule`; в обоих случаях сотрудник
   не попадает в результат.

## 10. Вывод

В ЛР1/ЛР2 были построены модель предметной области и поисковые операции.
В ЛР3 они превращены в агентную обработку знаний: SPADE-агенты в одном файле
принимают параметры, асинхронно обмениваются сообщениями и проверяют
протокол; OSTIS sc-агент и C++-агент реагируют на инициированные действия и
формируют связную sc-структуру результата с дугами принадлежности классам.
Обе реализации дают согласованный результат на общих сценариях.

## 11. Состав поставки

```
lab3_working_time/
├── README.md                         # этот файл
├── rdf/working_time.rdf              # OWL/RDF-онтология + данные
├── knowledge-base/personnel_management/
│   ├── concepts/ relations/ entities/ ontologies/
│   └── templates/                    # 5 sc-шаблонов ЛР2 + README
├── sparql/
│   ├── lab2_requests.txt             # запросы ЛР2
│   ├── lab3_queries.txt              # Q1/Q2 ЛР3, параметры, результаты
│   └── execute_queries.py            # контрольное выполнение Q1/Q2
├── spade/                            # semantic_spade_agents.py, README
├── scp/                              # SCP-программа, sc-агент, UI, тесты
├── problem-solver/                   # C++-модуль, тесты, скрипты
├── ostis/                            # repo.path, конфигурация, скрипты проверки
├── results/                          # JSON/логи прогонов
└── spade/logs/                       # журнал SPADE
```

## 12. Зависимости и воспроизводимость

| Компонент | Версия |
|---|---|
| Python | 3.12+ (в рабочем venv — 3.14) |
| SPADE | 4.3.0 |
| RDFLib | 7.6.0 |
| pyjabber | 0.5.2 |
| ostis-example-app | 0.10.0, ревизия `48218b5` |
| sc-machine / sc-builder | 0.10.5 |
| py-sc-client | 0.4.0 |
| CMake | 3.28.3 |
| Conan | 2.32.0 |
| GCC | 13.3.0 |
| Google Test | 1.14.0 |

Порядок запуска:

1. SPADE: `spade/README.md` (один файл, встроенный XMPP-сервер).
2. OSTIS: `ostis/README.md` (сборка `kb.bin`, запуск sc-machine, тесты).
3. C++: `problem-solver/README.md` (`conan install`, CMake, ctest,
   `run-cpp-agent.sh --check`).
