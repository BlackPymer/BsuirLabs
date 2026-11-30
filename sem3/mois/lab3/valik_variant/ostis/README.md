# Запуск OSTIS-части ЛР3

## Версии

| Компонент | Версия / ревизия |
|---|---|
| ostis-example-app | 0.10.0, ревизия `48218b5` |
| sc-machine | 0.10.5 |
| scp-machine | из состава ostis-example-app 0.10.0 |
| fixed-search-strategy-template-processing-module | из состава ostis-example-app |
| sc-builder | 0.10.5 |
| py-sc-client | 0.4.0 |
| Python (sc-web venv) | 3.12.3 |

## Файлы

| Файл | Назначение |
|---|---|
| `repo.path` | список подключаемых баз знаний |
| `ostis-example-app.ini` | конфигурация sc-machine (абсолютные пути к `kb.bin` и логам) |
| `test_scp.py` | проверка SCP-программ и sc-агента |
| `test_ui_command.py` | проверка пользовательских команд |
| `../results/scp_tests.json` | результаты SCP/sc-агента |
| `../results/ui_command.json` | результаты пользовательских команд |
| `../results/ostis_run.log` | журнал запуска sc-machine |

`kb.bin/` и `logs/` — генерируемые каталоги; они не входят в поставку и
создаются командами ниже.

## Сборка базы знаний

```sh
cd valik_variant/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
$APP/install/sc-machine/bin/sc-builder -i repo.path -o kb.bin --clear
```

`repo.path` подключает:

- базовую БЗ `ostis-example-app/knowledge-base/` (кроме
  `ui_main_menu.scs`, как в эталонной конфигурации);
- `valik_variant/knowledge-base/personnel_management/` — 39 SCs-файлов
  предметной области, включая 5 sc-шаблонов;
- `valik_variant/scp/` — 11 файлов SCP-программ, sc-агента, действий и
  пользовательских команд.

## Запуск sc-machine

```sh
cd valik_variant/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
export LD_LIBRARY_PATH="$APP/install/sc-machine/lib:$APP/install/scp-machine/lib:$APP/install/scl-machine/lib:$APP/install/fixed-search-strategy-template-processing-module/lib:${LD_LIBRARY_PATH:-}"
$APP/install/sc-machine/bin/sc-machine \
  -s "$PWD/kb.bin" \
  -e "$APP/install/sc-machine/lib/extensions;$APP/install/scp-machine/lib/extensions;$APP/install/scl-machine/lib/extensions;$APP/install/fixed-search-strategy-template-processing-module/lib/extensions;../problem-solver/build/Release/extensions" \
  -c "$PWD/ostis-example-app.ini"
```

Для запуска только OSTIS-части C++-расширение можно не подключать. Для
совместной проверки SCP- и C++-реализаций оно подключается; классы действий
у них разные, конфликта нет.

## Проверка SCP и sc-агента

```sh
cd valik_variant/ostis
$APP/interface/sc-web/.venv/bin/python test_scp.py --all
```

`test_scp.py`:
- создаёт действие `action_scp_interpretation_request` с `rrel_1` =
  тестовая программа и пустой `rrel_2` (так же, как UI-команда
  «Запустить scp-программу»);
- читает результат тестовой программы по маркеру `test_result_*` и
  `nrel_result`;
- создаёт действие `action_search_department_executors`, как это делает
  sc-агент/UI, и проверяет статус и `nrel_result`.

Фактические результаты (`results/scp_tests.json`):

| Тест | Статус | Результат |
|---|---|---|
| SCP-1 `department_it` + `position_ml_developer` | successfully | сотрудник, Сидоров, Петрова, Фёдоров |
| SCP-2 `department_it` + `position_qa` | successfully | сотрудник, Сидоров (Морозов исключён) |
| SCP-3 `organization_it_soft` вместо подразделения | successfully (программа вернула ошибку) | результата нет |
| SCP-AGENT-1 `department_it` + `position_ml_developer` | successfully | сотрудник, Сидоров, Петрова, Фёдоров |
| SCP-AGENT-2 `department_it` + `position_qa` | successfully | сотрудник, Сидоров |
| SCP-AGENT-3 `organization_it_soft` | unsuccessfully | нет результата |
| SCP-AGENT-4 нет `position` | unsuccessfully | нет результата |
| SCP-AGENT-5 `department_hr` + `position_qa` | successfully | сотрудник, Иванов (пустой по исполнителям) |
| SCP-AGENT-6 повтор SCP-AGENT-1 | successfully | состав совпадает |

Дополнительно `test_scp.py --all` выполняет прямой поиск по структуре
sc-шаблонов 2/5/3 (`ScTemplate`): для `department_it` +
`position_ml_developer` найдены сотрудники `Петрова`, `Фёдоров` и
руководитель `Сидоров`. Это совпадает с результатом sc-агента и SCP-1.

## Проверка пользовательских команд

```sh
$APP/interface/sc-web/.venv/bin/python test_ui_command.py
```

Скрипт проверяет:

- `ui_menu_for_searching_department_executors` и
  `ui_menu_for_searching_department_executors_cpp` имеют классы
  `ui_user_command_class_atom` и `ui_user_command_class_view_kb`;
- у обеих есть `ui_nrel_command_template`;
- действие, построенное по шаблону команды (rrel_1/rrel_2), выполняется и
  возвращает тот же результат, что прямой вызов агента.

Фактические результаты (`results/ui_command.json`): обе команды успешно
выполнили сценарии `department_it + position_ml_developer` (4 элемента) и
`department_it + position_qa` (2 элемента).

## Замечание о запуске в sc-web

Команда появляется в меню sc-web автоматически после загрузки БЗ. При
вызове из интерфейса sc-web сам создаёт действие по
`ui_nrel_command_template`; `test_ui_command.py` воспроизводит ровно это
действие программно, чтобы результат можно было проверить автоматически.
