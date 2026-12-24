# OSTIS-часть ЛР3 — «Учёт рабочего времени»

SCP-программа, sc-агент, пользовательские команды и тестовые программы для
поиска сотрудников подразделения на заданной должности с привязанным графиком
работы.

## Состав

| Файл | Назначение |
|---|---|
| `action_search_working_time_records.scs` | класс действия SCP-реализации |
| `program_for_searching_working_time_records.scs` | основная SCP-программа |
| `agent_program_for_searching_working_time_records.scs` | агентная SCP-программа |
| `sc_agent_for_searching_working_time_records.scs` | спецификация sc-агента |
| `sc_agent_for_searching_working_time_records_cpp.scs` | спецификация C++-агента |
| `ui_menu_for_searching_working_time_records.scs` | пользовательская команда SCP-реализации |
| `action_search_working_time_records_cpp.scs` | класс действия C++-реализации |
| `ui_menu_for_searching_working_time_records_cpp.scs` | пользовательская команда C++-реализации |
| `test_program_for_searching_dev_programmers.scs` | тест: `otdel_razrabotki` + `programmist` |
| `test_program_for_searching_testers.scs` | тест: `otdel_razrabotki` + `tester` (пустой результат) |
| `test_program_for_searching_with_incorrect_argument.scs` | тест: некорректный аргумент |

Классы действий SCP- и C++-реализаций разные
(`action_search_working_time_records` и
`action_search_working_time_records_cpp`), поэтому одно действие не
обрабатывается двумя реализациями одновременно. Аргументы и смысл результата
у них совпадают.

## Интерфейс SCP-программы

```
program_for_searching_working_time_records
  rrel_1  in   .._department   — экземпляр concept_department
  rrel_2  in   .._position     — экземпляр concept_position
  rrel_3  out  .._result       — структура:
                                 concept_employee + подходящие сотрудники
                                 + concept_schedule + их графики
```

В структуру результата вместе с узлами включаются **связи с их классами**:

- `concept_employee -> сотрудник` (дуга принадлежности классу);
- `concept_schedule -> график` (дуга принадлежности классу, один раз на
  график).

Это нужно, чтобы sc-web отображал результат как связный граф/SCs-текст, а не
как набор изолированных узлов. Один и тот же график не добавляется повторно:
перед добавлением проверяется наличие узла графика в структуре.

Правила:

- неверный класс `.._department` или `.._position` → результат не
  формируется, агентная программа завершает действие неуспешно;
- нет подходящих сотрудников → структура с `concept_employee`, действие
  успешно (пустой результат);
- есть подходящие сотрудники → структура с `concept_employee`,
  сотрудниками, `concept_schedule`, графиком и дугами принадлежности.

## Соответствие sc-шаблонам ЛР2

| Этап программы | Шаблон ЛР2 | Оператор SCP |
|---|---|---|
| поиск сотрудников отдела | `@search_department_employees_template` | `searchSetStr5` по `nrel_works_in` |
| проверка класса сотрудника | `@search_employee_by_department_and_position_template` | `searchElStr3` по `concept_employee` |
| проверка должности | `@search_employee_by_department_and_position_template` | `searchElStr5` по `nrel_has_position` |
| поиск графика (доп. условие) | `@search_employee_characteristics_template` | `searchElStr5` по `nrel_has_schedule` |

Перебор кандидатов — `searchElStr3` по множеству `.._employees` с удалением
обработанной дуги `eraseEl`; цикл завершается, когда множество исчерпано.
Исходные знания не изменяются; временные множества удаляются по мере
перебора.

## sc-агент

`sc_agent_for_searching_working_time_records`:

- первичное условие — `sc_event_after_generate_outgoing_arc` →
  `action_initiated`;
- условие инициирования — действие класса
  `action_search_working_time_records` + `action_initiated`;
- ожидаемый результат — `concept_employee _-> .._employee`;
- ключевые элементы — `action_initiated`,
  `action_search_working_time_records`;
- реализация — `agent_program_for_searching_working_time_records` +
  `program_for_searching_working_time_records`, активный scp-агент
  `scp_agent_for_searching_working_time_records`.

Агентная программа получает действие и аргументы, вызывает основную
программу, ждёт `waitReturn`, проверяет `ifVarAssign` и связывает результат с
действием через `nrel_result`.

## Пользовательские команды

- `ui_menu_for_searching_working_time_records` — команда SCP-реализации;
- `ui_menu_for_searching_working_time_records_cpp` — команда C++-реализации.

Обе — `ui_user_command_class_atom` + `ui_user_command_class_view_kb`, с
`ui_nrel_command_template`, где `ui_arg_1` → `rrel_1`, `ui_arg_2` →
`rrel_2`. Проверка — `../ostis/test_ui_command.py`.

## Тестовые программы

| Тест | Аргументы | Ожидание |
|---|---|---|
| SCP-1 | `otdel_razrabotki`, `programmist` | успех; сотрудник, график работы, Иванов, График 5/2, Петров, Сидорова |
| SCP-2 | `otdel_razrabotki`, `tester` | успех; только `сотрудник` (пустой результат) |
| SCP-3 | `grafik_5_2` вместо отдела | ошибка, результата нет |

Запуск и проверка — `../ostis/test_scp.py`.
