# Запуск OSTIS-части ЛР3 (Учёт рабочего времени)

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
cd lab3/maksos_variant/lab3_working_time/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
$APP/install/sc-machine/bin/sc-builder -i repo.path -o kb.bin --clear
```

`repo.path` подключает:

- базовую БЗ `ostis-example-app/knowledge-base/` (кроме
  `ui_main_menu.scs`, как в эталонной конфигурации);
- `lab3_working_time/knowledge-base/personnel_management/` — SCs-файлы
  предметной области, включая 5 sc-шаблонов;
- `lab3_working_time/scp/` — SCP-программы, sc-агент, действия,
  пользовательские команды и тестовые программы.

## Запуск sc-machine

```sh
cd lab3/maksos_variant/lab3_working_time/ostis
APP=/home/maksim/Documents/labs/tools/ostis-example-app
export LD_LIBRARY_PATH="$APP/install/sc-machine/lib:$APP/install/scp-machine/lib:$APP/install/scl-machine/lib:$APP/install/fixed-search-strategy-template-processing-module/lib:${LD_LIBRARY_PATH:-}"
$APP/install/sc-machine/bin/sc-machine \
  -s "$PWD/kb.bin" \
  -e "$APP/install/sc-machine/lib/extensions;$APP/install/scp-machine/lib/extensions;$APP/install/scl-machine/lib/extensions;$APP/install/fixed-search-strategy-template-processing-module/lib/extensions;../problem-solver/build/Release/extensions" \
  -c "$PWD/ostis-example-app.ini"
```

C++-расширение можно не подключать при проверке только SCP/sc-агента.
Классы действий SCP- и C++-реализаций разные, конфликта нет.

## Проверка SCP и sc-агента

```sh
cd lab3/maksos_variant/lab3_working_time/ostis
$APP/interface/sc-web/.venv/bin/python test_scp.py --all
```

`test_scp.py` создаёт действие `action_scp_interpretation_request` с `rrel_1`
= тестовая программа и пустой `rrel_2`, читает результат по маркеру
`test_result_*`, а для sc-агента создаёт действие
`action_search_working_time_records`.

Фактические результаты (`results/scp_tests.json`):

| Тест | Статус | Результат (только sc-узлы структуры) |
|---|---|---|
| SCP-1 `otdel_razrabotki` + `programmist` | successfully | сотрудник, Иванов, график работы, График 5/2, Петров, Сидорова |
| SCP-2 `otdel_razrabotki` + `tester` | successfully | сотрудник (пустой результат) |
| SCP-3 `grafik_5_2` вместо отдела | successfully (программа вернула ошибку) | результата нет |
| SCP-AGENT-1 `otdel_razrabotki` + `programmist` | successfully | те же 6 узлов |
| SCP-AGENT-2 `otdel_razrabotki` + `tester` | successfully | сотрудник |
| SCP-AGENT-3 неверный класс отдела | unsuccessfully | нет результата |
| SCP-AGENT-4 отсутствует `position` | unsuccessfully | нет результата |
| SCP-AGENT-5 неверный класс должности | unsuccessfully | нет результата |
| SCP-AGENT-6 повтор SCP-AGENT-1 | successfully | состав совпадает |

В структуре результата кроме узлов присутствуют дуги принадлежности
классам: `concept_employee -> сотрудник` и
`concept_schedule -> график`. Именно поэтому в `scp/program_...scs`
используются шаги `searchSetStr3` для включения этих дуг в результат.
Соколов С. С. (без графика) в результат не попадает.

Дополнительно `test_scp.py --all` выполняет прямой поиск по шаблонам
(с учётом условия наличия графика): найдены сотрудники Иванов, Петров,
Сидорова и рабочие дни 01.03.2024, 02.03.2024.

## Проверка пользовательских команд

```sh
$APP/interface/sc-web/.venv/bin/python test_ui_command.py
```

Проверяются команды `ui_menu_for_searching_working_time_records` (SCP) и
`ui_menu_for_searching_working_time_records_cpp` (C++): классы
`ui_user_command_class_atom`/`ui_user_command_class_view_kb`, наличие
`ui_nrel_command_template`, выполнение действия с аргументами из шаблона.

Фактические результаты (`results/ui_command.json`): обе команды успешно
выполнили сценарии `otdel_razrabotki + programmist` (6 узлов) и
`otdel_razrabotki + tester` (1 узел, пустой результат).

## Замечание о запуске в sc-web

Команда появляется в меню sc-web автоматически после загрузки БЗ.
`test_ui_command.py` воспроизводит действие, которое создаёт интерфейс по
`ui_nrel_command_template`, чтобы результат можно было проверить
автоматически.
