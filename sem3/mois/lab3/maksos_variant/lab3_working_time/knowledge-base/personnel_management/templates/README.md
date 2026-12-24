# SC-шаблоны с фиксированной стратегией поиска

Предметная область: «Учёт рабочего времени».

Все шаблоны имеют тип `nrel_fixed_search_strategy_template` и используют
стандартные роли OSTIS: `rrel_init_template`, `rrel_next_template`,
`rrel_template`, `rrel_template_input_params`,
`rrel_template_output_params`.

Шаблоны построены по той же схеме, что и эталонная bank-БЗ: один этап
(`rrel_init_template`) содержит не более одной связи между сущностями, а
более сложный поиск разбивается на цепочку подшаблонов через
`rrel_next_template`.

Переменные sc-элементы имеют системные идентификаторы вида `.._employee`,
`.._department`, `.._position`, `.._schedule`.

## 1. Поиск экземпляров заданного класса

Файл: `template_search_staff_employees.scs`
Шаблон: `@search_staff_employees_template`
Этапов: 1.

| Элемент | Значение |
|---|---|
| Входные параметры | нет |
| Выходные параметры | `.._employee` (класс `concept_staff_employee`) |
| Фиксированные элементы | `concept_staff_employee`, дуга `<-_` |
| Переменные элементы | `.._employee` |

Положительный пример: `Иванов_ИИ` (штатный сотрудник) — 1 результат.
Остальные сотрудники (`Петров_ПП`, `Сидорова_АА`, `Соколов_СС`) не
являются экземплярами `concept_staff_employee`.

## 2. Поиск сотрудников заданного отдела

Файл: `template_search_department_employees.scs`
Шаблон: `@search_department_employees_template`
Этапов: 1.

| Элемент | Значение |
|---|---|
| Входные параметры | `.._department` (`concept_department`) |
| Выходные параметры | `.._employee` (`concept_employee`) |
| Фиксированные элементы | `nrel_works_in` |
| Переменные элементы | `.._department`, `.._employee` |

Положительный пример: `otdel_razrabotki` → `Иванов_ИИ`, `Петров_ПП`,
`Сидорова_АА`, `Соколов_СС` (4 сотрудника).

## 3. Характеристики сотрудника: должность и график

Файл: `template_search_employee_characteristics.scs`
Шаблон: `@search_employee_characteristics_template`
Этапов: 2, по одной связи на этап.

| Этап | Вход | Связь | Выход |
|---|---|---|---|
| 1 | `.._employee` (`concept_employee`) | `nrel_has_position` | `.._position` (`concept_position`) |
| 2 | `.._employee` (`concept_employee`) | `nrel_has_schedule` | `.._schedule` (`concept_schedule`) |

Положительный пример: `Иванов_ИИ` → `Программист`, `График 5/2`;
`Петров_ПП`, `Сидорова_АА` — аналогично. Для `Соколов_СС` второй этап не
даёт результата (график не задан).

## 4. Семантическая окрестность сотрудника

Файл: `template_search_employee_neighborhood.scs`
Шаблон: `@search_employee_neighborhood_template`
Этапов: 3, по одной связи на этап.

| Этап | Вход | Связь | Выход |
|---|---|---|---|
| 1 | `.._employee` (`concept_employee`) | `nrel_works_in` | `.._department` (`concept_department`) |
| 2 | `.._employee` (`concept_employee`) | `nrel_has_position` | `.._position` (`concept_position`) |
| 3 | `.._employee` (`concept_employee`) | `nrel_has_schedule` | `.._schedule` (`concept_schedule`) |

Положительный пример: `Иванов_ИИ` → `otdel_razrabotki`, `programmist`,
`grafik_5_2`. Для `Соколов_СС` третий этап не даёт результата.

## 5. Сотрудники отдела на заданной должности

Файл: `template_search_employee_by_department_and_position.scs`
Шаблон: `@search_employee_by_department_and_position_template`
Этапов: 2, по одной связи на этап.

| Этап | Вход | Связь | Выход |
|---|---|---|---|
| 1 | `.._department` (`concept_department`) | `nrel_works_in` | `.._employee` (`concept_employee`) |
| 2 | `.._employee` (`concept_employee`), `.._position` (`concept_position`) | `nrel_has_position` | `.._position` (`concept_position`) |

Положительный пример: `otdel_razrabotki` + `programmist` → `Иванов_ИИ`,
`Петров_ПП`, `Сидорова_АА`, `Соколов_СС`.
Отрицательный пример: `otdel_razrabotki` + `tester` → 0 (должность
`tester` существует, но сотрудников на ней нет).

## Использование шаблонов в ЛР3

| Шаблон | Роль в задаче |
|---|---|
| `@search_department_employees_template` | найти сотрудников отдела |
| `@search_employee_by_department_and_position_template` | оставить сотрудников на заданной должности |
| `@search_employee_characteristics_template` | проверить наличие графика (дополнительное условие) |

SCP-программа `program_for_searching_working_time_records` выполняет
структурный поиск, соответствующий этим шаблонам, операторами
`searchSetStr5`/`searchElStr5`, а в результат добавляет дуги принадлежности
классам `concept_employee -> сотрудник` и `concept_schedule -> график`.
