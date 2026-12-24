# C++-реализация sc-агента (пункт 8*) — «Учёт рабочего времени»

Модуль решателя задач для sc-machine: C++-агент для предметной области
«Учёт рабочего времени», работающий средствами C++ API sc-памяти без вызова
SCP-программы.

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
| `working-time-processing-module/agent/` | класс `SearchWorkingTimeRecordsAgent` |
| `working-time-processing-module/keynodes/` | ключевые sc-элементы |
| `working-time-processing-module/working_time_processing_module.*` | регистрация модуля |
| `working-time-processing-module/test/` | 7 Google Test-сценариев |
| `tools/check_agents.py` | проверка на работающей sc-machine |
| `run-cpp-agent.sh` | сборка/запуск машины с модулем |

## Ключевые sc-элементы

- класс действия: `action_search_working_time_records_cpp`;
- классы аргументов: `concept_department`, `concept_position`;
- классы результата: `concept_employee`, `concept_schedule`;
- отношения: `nrel_works_in`, `nrel_has_position`, `nrel_has_schedule`,
  `nrel_result`.

Класс действия C++-агента отличается от класса SCP-агента
(`action_search_working_time_records`), поэтому одно действие не
обрабатывается двумя реализациями.

## Алгоритм

1. `GetArguments<2>()` — отдел и должность.
2. Проверка существования и классов `concept_department`/`concept_position`;
   иначе `FinishWithError`.
3. Перебор сотрудников по `nrel_works_in`; проверка `concept_employee`,
   должности `nrel_has_position` и наличия графика `nrel_has_schedule`
   (дополнительное условие).
4. В результат включаются:
   - сотрудник и дуга `concept_employee -> сотрудник`;
   - график, узел класса `concept_schedule` и дуга
     `concept_schedule -> график` (график добавляется один раз).
5. `action.SetResult(result)` и `FinishSuccessfully()`.

Пустой результат — успешное действие со структурой, ошибка аргументов —
`action_finished_with_error`.

## Сборка и тесты

```sh
cd problem-solver
conan install . --build=missing
cmake --preset conan-release
cmake --build --preset conan-release
cd build/Release && ctest --output-on-failure
```

Результат: **7/7 тестов пройдено**. Отчёт — `../results/cpp_tests.txt`,
проверка на живой sc-машине — `../results/cpp_agent_check.txt`.

Покрыты сценарии: несколько подходящих сотрудников с общим графиком,
пустой результат, отсев сотрудника без графика, отсутствие аргументов,
неверный класс отдела, неверный класс должности, повторный запрос.
Дополнительно проверяется наличие в результате дуг принадлежности классам.

## Запуск на sc-machine

```sh
cd problem-solver
./run-cpp-agent.sh --build --kb --check --no-web
```

Ожидаемый результат проверки: `action_finished_successfully`, сотрудники
Иванов, Петров, Сидорова, график 5/2 и класс `график работы`.
