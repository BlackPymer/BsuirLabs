# C++-реализация sc-агента (пункт 8*) — вариант 26

Модуль решателя задач для sc-machine: C++-агент, который выполняет ту же
задачу, что SCP-программа, но непосредственно средствами C++ API
sc-памяти, без вызова SCP-программы.

## Версии

| Компонент | Версия |
|---|---|
| sc-machine | 0.10.5 |
| CMake | 3.28.3 |
| Conan | 2.32.0 |
| GCC / g++ | 13.3.0 |
| C++ | 17 |
| Google Test | 1.14.0 |

## Состав

| Путь | Назначение |
|---|---|
| `personnel-processing-module/agent/` | класс `SearchDepartmentExecutorsAgent` |
| `personnel-processing-module/keynodes/` | ключевые sc-элементы |
| `personnel-processing-module/personnel_processing_module.*` | регистрация модуля |
| `personnel-processing-module/test/` | 8 Google Test-сценариев |
| `tools/check_agents.py` | проверка на работающей sc-machine |
| `run-cpp-agent.sh` | сборка/запуск машины с модулем |

## Ключевые sc-элементы

- класс действия: `action_search_department_executors_cpp`;
- классы аргументов: `concept_department`, `concept_position`;
- классы результата: `concept_employee`, `concept_staff_employee`;
- отношения: `nrel_works_in`, `nrel_holds_position`, `nrel_is_head_of`,
  `nrel_has_supervisor`, `nrel_result`.

Класс действия C++-агента **отличается** от класса SCP-агента
(`action_search_department_executors`), поэтому оба агента не обрабатывают
одно и то же действие. Для пользователя созданы две команды:
`ui_menu_for_searching_department_executors` (SCP) и
`ui_menu_for_searching_department_executors_cpp` (C++).

Спецификация C++-агента на SCs-коде:
`../scp/sc_agent_for_searching_department_executors_cpp.scs`. Она задаёт
первичное условие, условие инициирования, результат, класс действия,
ключевые элементы и платформозависимую реализацию со ссылками на
`search_department_executors_agent.cpp/.hpp`; аргументы и смысл результата
совпадают со спецификацией SCP-агента.

## Алгоритм

1. `GetArguments<2>()` — подразделение и должность.
2. Проверка существования элементов и принадлежности классам
   `concept_department` / `concept_position`; иначе `FinishWithError`.
3. Поиск руководителя по `nrel_is_head_of`; если нет — успешный пустой
   результат (структура с `concept_employee`).
4. Перебор сотрудников по `nrel_works_in`:
   - только `concept_staff_employee`;
   - только заданная должность `nrel_holds_position`;
   - только если `nrel_has_supervisor` ведёт к найденному руководителю.
5. Результат — структура: `concept_employee`, руководитель, подходящие
   сотрудники. Дубликаты исключаются проверкой `result.Has`.
6. `action.SetResult(result)` и `FinishSuccessfully()`.

Пустой результат и ошибка различаются: пустой результат — успешное действие
со структурой, ошибка — `action_finished_with_error`.

## Сборка и тесты

```sh
cd valik_variant/problem-solver
conan install . --build=missing
cmake --preset conan-release
cmake --build --preset conan-release
cd build/Release && ctest --output-on-failure
```

Результат: **8/8 тестов пройдено**. Отчёт `../results/cpp_tests.txt`,
проверка на живой sc-машине — `../results/cpp_agent_check.txt`. Покрыты
сценарии:

| Тест | Что проверяет |
|---|---|
| `ReturnsMatchingStaffEmployees` | несколько подходящих, отсев по должности, руководителю и классу |
| `ReturnsEmptyResultWithoutEmployees` | корректный пустой результат |
| `ExcludesCandidateByAdditionalCondition` | кандидат есть, но руководитель другой |
| `ReturnsEmptyResultWithoutHead` | у подразделения нет руководителя |
| `FailsWithoutArguments` | отсутствуют аргументы |
| `FailsForInvalidDepartmentClass` | подразделение неверного класса |
| `FailsForInvalidPositionClass` | должность неверного класса |
| `RepeatedRequestReturnsSameResult` | повторный запрос, отсутствие дублей |

## Запуск на sc-machine

```sh
cd valik_variant/problem-solver
./run-cpp-agent.sh --build --kb --check --no-web
```

Скрипт собирает модуль, при необходимости пересобирает базу знаний,
запускает sc-machine с расширениями scp-machine/scl-machine и модулем
`libpersonnel-processing-module.so`, затем `tools/check_agents.py` создаёт
действие `action_search_department_executors_cpp` и печатает результат.

Ожидаемый вывод проверки:

```
C++-агент: action_finished_successfully
  аргументы: Отдел разработки, ML-разработчик
  результат (4):
    сотрудник
    Сидоров Пётр Алексеевич
    Фёдоров Никита Владимирович
    Петрова Анна Сергеевна
```
