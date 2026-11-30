# SC-шаблоны с фиксированной стратегией поиска

Предметная область: «Управление персоналом» (вариант 26).

Все шаблоны имеют тип `nrel_fixed_search_strategy_template` и используют
стандартные роли OSTIS: `rrel_init_template`, `rrel_next_template`,
`rrel_template`, `rrel_template_input_params`,
`rrel_template_output_params`.

Шаблоны построены по той же схеме, что и эталонная bank-БЗ: один этап
(`rrel_init_template`) содержит не более одной связи между сущностями
(одна дуга отношения), а более сложный поиск разбивается на цепочку
подшаблонов через `rrel_next_template`. Выходной параметр предыдущего
этапа становится входным параметром следующего; связывание выполняется по
общему классу параметра (например, `concept_employee`).

Переменные sc-элементы имеют системные идентификаторы вида `.._employee`,
`.._department`, `.._head`, `.._position`, `.._organization`.

## 1. Поиск экземпляров заданного класса

Файл: `template_search_staff_employees.scs`
Шаблон: `@search_staff_employees_template`
Этапов: 1.

| Элемент | Значение |
|---|---|
| Входные параметры | нет (возвращаются все экземпляры класса) |
| Выходные параметры | `.._employee` |
| Фиксированные элементы | класс `concept_staff_employee`, дуга принадлежности `<-_` |
| Переменные элементы | `.._employee` |

Порядок сопоставления: находятся все sc-узлы, связанные дугой
принадлежности с классом `concept_staff_employee`; каждый узел становится
значением `.._employee`.

Положительный пример: без входных данных находятся `employee_ivanov`,
`employee_sidorov`, `employee_petrova`, `employee_fedorov`, `employee_morozov`
(5 результатов).

## 2. Поиск пар сущностей, связанных бинарным отношением

Файл: `template_search_department_employees.scs`
Шаблон: `@search_department_employees_template`
Этапов: 1.

| Элемент | Значение |
|---|---|
| Входные параметры | `.._department` (класс `concept_department`) |
| Выходные параметры | `.._employee` (класс `concept_employee`) |
| Фиксированные элементы | `nrel_works_in` |
| Переменные элементы | `.._department`, `.._employee` |

Порядок сопоставления: входной узел фиксируется как `.._department`;
находится дуга `nrel_works_in` от сотрудника к этому подразделению;
сотрудник проверяется на принадлежность классу `concept_employee`.

Положительный пример: `department_it` → 5 сотрудников, `department_hr` → 1.
Отрицательный пример: `organization_it_soft` (не подразделение) → 0.

## 3. Конструкция с ролевыми отношениями и характеристиками

Файл: `template_search_department_head_with_position.scs`
Шаблон: `@search_department_head_with_position_template`
Этапов: 2, по одной дуге на этап.

| Этап | Вход | Дуга | Выход |
|---|---|---|---|
| 1 | `.._department` (`concept_department`) | `nrel_is_head_of` | `.._head` (`concept_employee`) |
| 2 | `.._head` (`concept_employee`) | `nrel_holds_position` | `.._position` (`concept_position`) |

Порядок сопоставления: сначала по входному подразделению находится
руководитель (`nrel_is_head_of`), затем для найденного руководителя —
его должность (`nrel_holds_position`). Выход первого этапа
`.._head` передаётся во второй этап как вход по классу
`concept_employee`.

Положительный пример: `department_it` → `employee_sidorov` +
`position_it_head`; `department_hr` → `employee_ivanov` +
`position_hr_manager`.
Отрицательный пример: `position_qa` (не подразделение) → 0.

## 4. Фрагмент семантической окрестности понятия

Файл: `template_search_employee_neighborhood.scs`
Шаблон: `@search_employee_neighborhood_template`
Этапов: 3, по одной дуге на этап (всего три связанные sc-конструкции).

| Этап | Вход | Дуга | Выход |
|---|---|---|---|
| 1 | `.._head` (`concept_employee`) | `nrel_is_head_of` | `.._department` (`concept_department`) |
| 2 | `.._head` (`concept_employee`) | `nrel_holds_position` | `.._position` (`concept_position`) |
| 3 | `.._department` (`concept_department`) | `nrel_has_department` | `.._organization` (`concept_organization`) |

Порядок сопоставления: вокруг входного руководителя последовательно
строятся три конструкции: подразделение, которым он руководит; его
должность; организация, в состав которой входит найденное подразделение.
Первый этап передаёт `.._department` в третий этап по классу
`concept_department`; второй этап использует исходный вход `.._head`.

Положительный пример: `employee_sidorov` → `department_it`,
`position_it_head`, `organization_it_soft`; `employee_ivanov` →
`department_hr`, `position_hr_manager`, `organization_it_soft`.
Отрицательный пример: `employee_petrova` (не руководитель) → 0.

## 5. Составная конструкция с дополнительным условием на класс

Файл: `template_search_staff_employee_by_department_and_position.scs`
Шаблон: `@search_staff_employee_by_department_and_position_template`
Этапов: 2, по одной дуге на этап.

| Этап | Вход | Дуга | Выход |
|---|---|---|---|
| 1 | `.._department` (`concept_department`) | `nrel_works_in` | `.._employee` (`concept_staff_employee`) |
| 2 | `.._employee` (`concept_staff_employee`), `.._position` (`concept_position`) | `nrel_holds_position` | `.._position` (`concept_position`) |

Порядок сопоставления: на первом этапе находятся именно штатные
сотрудники заданного подразделения — дополнительное условие выражено
классом выходного параметра `concept_staff_employee` (внешние
совместители не проходят). На втором этапе для найденного сотрудника
проверяется заданная должность.

Положительный пример: `department_it` + `position_ml_developer` →
`employee_petrova`, `employee_fedorov` (2 результата).
Отрицательный пример: `department_hr` + `position_qa` → 0: в отделе кадров
нет сотрудника на должности QA-инженера. Отметим, что `department_it` +
`position_qa` теперь даёт `employee_morozov` (он штатный), поэтому для
отрицательного примера выбрано другое подразделение.

## Проверка синтаксиса и тестовые запуски

Все 39 SCs-файлов базы знаний и 11 файлов SCP/sc-агента/UI успешно
транслированы `sc-builder` 0.10.5
(ostis-example-app 0.10.0): для каждого файла получен статус `ok`, ошибок
разбора нет.

База знаний загружена в `sc-machine` 0.10.0, после чего этапы шаблонов
проверены поиском по sc-шаблонам через py-sc-client 0.4.0. Результаты:

| Шаблон | Положительный пример | Отрицательный пример |
|---|---|---|
| 1 | все штатные сотрудники — 5 | — |
| 2 | `department_it` — 5, `department_hr` — 1 | `organization_it_soft` — 0 |
| 3 | `department_it` — 1, `department_hr` — 1 | `position_qa` — 0 |
| 4 | `employee_sidorov` — 1, `employee_ivanov` — 1 | `employee_petrova` — 0 |
| 5 | `department_it` + `position_ml_developer` — 2 | `department_hr` + `position_qa` — 0 |

Все положительные примеры дали непустой результат, все отрицательные —
пустой.

## Использование шаблонов в ЛР3

В ЛР3 для общей задачи «подобрать исполнителей в подразделении на заданной
должности и согласовать с руководителем» используются:

| Шаблон | Роль в задаче |
|---|---|
| `@search_department_employees_template` | найти всех сотрудников подразделения |
| `@search_staff_employee_by_department_and_position_template` | оставить штатных сотрудников на заданной должности |
| `@search_department_head_with_position_template` | найти руководителя подразделения и его должность |

SCP-программа `program_for_searching_department_executors` выполняет
структурный поиск, соответствующий этим шаблонам, напрямую операторами
`searchSetStr5`/`searchElStr5`. Дополнительное условие «непосредственный
руководитель сотрудника совпадает с руководителем подразделения» проверяется
отношением `nrel_has_supervisor`; оно же исключает самого руководителя.
