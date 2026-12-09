# OSTIS-часть ЛР3 (вариант 26)

SCP-программа, sc-агент, пользовательские команды и тестовые программы для
задачи «подобрать исполнителей в подразделении на заданной должности и
согласовать с руководителем».

## Состав

| Файл | Назначение |
|---|---|
| `action_search_department_executors.scs` | класс действия SCP-реализации |
| `program_for_searching_department_executors.scs` | основная SCP-программа |
| `agent_program_for_searching_department_executors.scs` | агентная SCP-программа |
| `sc_agent_for_searching_department_executors.scs` | спецификация sc-агента |
| `sc_agent_for_searching_department_executors_cpp.scs` | спецификация C++-агента (SCg/SCs, платформозависимая реализация) |
| `ui_menu_for_searching_department_executors.scs` | пользовательская команда SCP-реализации |
| `action_search_department_executors_cpp.scs` | отдельный класс действия C++-реализации |
| `ui_menu_for_searching_department_executors_cpp.scs` | пользовательская команда C++-реализации |
| `test_program_for_searching_it_ml_executors.scs` | тест: IT + ML-разработчик |
| `test_program_for_searching_it_qa_executors.scs` | тест: IT + QA-инженер |
| `test_program_for_searching_with_incorrect_argument.scs` | тест: некорректный аргумент |

Классы действий SCP- и C++-реализаций **разные**
(`action_search_department_executors` и
`action_search_department_executors_cpp`), поэтому одно действие не
обрабатывается двумя реализациями одновременно. Семантика и аргументы
(`rrel_1` — подразделение, `rrel_2` — должность) совпадают.

## Интерфейс SCP-программы

```
program_for_searching_department_executors
  rrel_1  in   .._department   — экземпляр concept_department
  rrel_2  in   .._position     — экземпляр concept_position
  rrel_3  out  .._result       — структура concept_employee:
                                 руководитель + подходящие сотрудники
```

В структуру результата вместе с узлами включаются дуги
`concept_employee -> сотрудник` (и `concept_employee -> руководитель`).
Это нужно, чтобы sc-web отображал результат как связный граф/SCs-текст,
а не как набор изолированных узлов.

Правила:
- неверный класс `.._department` или `.._position` → результат не
  формируется, агентная программа завершает действие неуспешно;
- руководитель не найден → формируется пустая структура (только
  `concept_employee`), действие успешно;
- нет подходящих сотрудников → структура с классом и руководителем,
  действие успешно (пустой результат);
- есть подходящие сотрудники → структура с классом, руководителем и
  сотрудниками.

## Соответствие sc-шаблонам ЛР2

| Этап программы | Шаблон ЛР2 | Оператор SCP |
|---|---|---|
| поиск всех сотрудников подразделения | `@search_department_employees_template` | `searchSetStr5` по `nrel_works_in` |
| фильтр «штатный сотрудник» | `@search_staff_employee_by_department_and_position_template` | `searchElStr3` по `concept_staff_employee` |
| проверка должности | `@search_staff_employee_by_department_and_position_template` | `searchElStr5` по `nrel_holds_position` |
| поиск руководителя | `@search_department_head_with_position_template` | `searchSetStr5` по `nrel_is_head_of` |
| дополнительное условие | — (новое в ЛР3) | `searchElStr5` по `nrel_has_supervisor` к найденному руководителю |

Перебор кандидатов — `searchElStr3` по множеству `.._employees` с удалением
обработанной дуги `eraseEl`; цикл завершается, когда множество исчерпано.
Исходные знания не изменяются; временные множества (`.._employees`,
`.._heads`) удаляются по мере перебора.

## sc-агент

`sc_agent_for_searching_department_executors`:
- первичное условие — `sc_event_after_generate_outgoing_arc` →
  `action_initiated`;
- условие инициирования — действие класса
  `action_search_department_executors` + `action_initiated`;
- ожидаемый результат — `concept_employee _-> .._employee`;
- ключевые элементы — `action_initiated`,
  `action_search_department_executors`;
- реализация — `agent_program_for_searching_department_executors` +
  `program_for_searching_department_executors`, активный scp-агент
  `scp_agent_for_searching_department_executors`.

Агентная программа получает действие и аргументы, проверяет их наличие,
вызывает основную программу, ждёт `waitReturn`, проверяет, сформирован ли
результат (`ifVarAssign`), и завершает действие успешно либо неуспешно.
Отсутствие аргумента и недопустимый класс аргумента дают
`action_finished_unsuccessfully`, а корректный пустой результат —
`action_finished_successfully`.

## Пользовательская команда

`ui_menu_for_searching_department_executors` — атомарная команда
(`ui_user_command_class_atom`, `ui_user_command_class_view_kb`) с шаблоном
`ui_nrel_command_template`, который создаёт действие
`action_search_department_executors` с `rrel_1`/`rrel_2` из `ui_arg_1`/
`ui_arg_2`. Команда появляется в меню sc-web и вызывает SCP-реализацию.

`ui_menu_for_searching_department_executors_cpp` — аналогичная команда для
C++-реализации (`action_search_department_executors_cpp`).

## Тестовые программы

Тестовые программы вызывают основную программу с фиксированными
аргументами и сохраняют результат в маркер (`test_result_*`) через
`nrel_result`, чтобы результат можно было проверить из sc-памяти.

| Тест | Аргументы | Ожидание | Факт |
|---|---|---|---|
| SCP-1 | `department_it`, `position_ml_developer` | руководитель + Петрова + Фёдоров | да |
| SCP-2 | `department_it`, `position_qa` | только руководитель (Морозов исключён) | да |
| SCP-3 | `organization_it_soft` вместо подразделения | ошибка, результата нет | да |

Запуск и проверка — `../ostis/test_scp.py` (см. `../ostis/README.md`).
