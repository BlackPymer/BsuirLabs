# OSTIS / sc-machine: событийная и агентная модель

Конспект для защиты: как устроен event-driven и agent-driven в sc-machine,
как это ложится на нашу лабу (bank-processing-module + scp).

Источники: официальная документация sc-machine >= 0.10.0
(Events API, Event Subscriptions API, Agents API, Actions API, Waiters API,
Modules API, sc-element Types), плюс код лабы.

---

## 0. Карта слоёв (то, в чём преподаватель «потерялся»)

OSTIS-система = база знаний + решатель задач + интерфейс + инструменты.

```
┌─────────────────────────────────────────────────────────────┐
│ Интерфейс (web/ui)                                          │
│   ui_menu_*.scs  → кнопка меню → порождает sc-действие      │
├─────────────────────────────────────────────────────────────┤
│ Решатель задач (sc-machine, процесс)                        │
│   ├─ sc-memory: граф знаний + API + очередь событий         │
│   ├─ sc-агенты (C++ .so, расширения)                        │
│   └─ scp-интерпретатор (scp-machine): выполняет scp-программы│
├─────────────────────────────────────────────────────────────┤
│ База знаний (SC-code): .scs/.scg → .scdb                    │
│   sc-узлы, sc-дуги, sc-рёбра, sc-ссылки (sc-link)           │
└─────────────────────────────────────────────────────────────┘
```

Важная мысль: «агент» в OSTIS существует сразу в нескольких ипостасях,
и это главный источник путаницы:

1. **Абстрактный sc-агент** — узел в базе знаний (`abstract_sc_agent`):
   спецификация «когда будить и что делать». У нас:
   `scp/sc_agent_for_searching_bank_borrowers.scs`.
2. **Реализация агента** — тоже узел в KB (`platform_dependent_abstract_sc_agent`
   или `platform_independent_abstract_sc_agent`) + ссылка на код/программу.
3. **Класс C++** — `bank-processing-module/agent/*.hpp|cpp`
   (или scp-программа для платформонезависимого варианта).
4. **Живая подписка в рантайме** — то, что создаёт `SC_MODULE_REGISTER(...)->Agent<T>()`:
   объект-подписка на sc-событие + callback.

То же с действием: `action_*` — узел-класс в KB, а `ScAction` — C++-обёртка
над конкретным узлом действия в памяти.

---

## 1. База знаний — это граф, а не записи

sc-memory хранит **sc-конструкции**: узлы (sc-node) и связи (sc-connector).

- **sc-узел** сам по себе не несёт знания. Знание — это минимум тройка.
- **sc-дуга (arc)** — ориентированная связь, **sc-ребро (edge)** —
  неориентированная; общее слово — **sc-коннектор** (connector).
- Типы: константный/переменный (const/var), постоянный/временный
  (perm/temp), положительный/отрицательный (pos/neg).
- **Common arc** (`=>`, `<=`) — «смысловая» связь между понятиями.
- **Membership arc** (`->`, `<-`) — принадлежность: классу, структуре,
  роли (`rrel_1`), нероли (`nrel_result`).
- **sc-link** — узел с содержимым (строка, число, файл);
  содержимое меняется через `SetLinkContent`.
- **sc-structure** — узел-множество, куда элементы включены
  membership-дугами. Результат действия — структура.
- **keynode** — «якорный» узел с системным идентификатором
  (`action_search_bank_borrowers`, `nrel_result`). Код ищет его по имени,
  а не по адресу; если нет — создаётся с нужным типом.

Пример из нашей KB (упрощённо, в терминах SC-code):

```
credit --(common arc)--> bank        <- membership -- nrel_has_owner
credit --(common arc)--> client      <- membership -- nrel_has_borrower
```

Именно такие 5-элементные конструкции и обходит наш агент
(`CreateIterator5`).

---

## 2. Событийная модель: что вообще считается событием

sc-machine — **event-driven**: изменения графа порождают события, а
подписчики на них реагируют. Издатель события не знает, кто его получит:
события кладутся в очередь, машина сама раздаёт их подписчикам.

**События порождают ровно три операции над памятью:**

1. `GenerateConnector` — создание sc-дуги / sc-ребра;
2. `EraseElement` — удаление sc-элемента;
3. `SetLinkContent` — изменение содержимого sc-link.

Отсюда правило OSTIS: **событие — это изменение связей, содержимого ссылки
или удаление элемента. Отдельного события «создан узел» нет.**

Почему (FAQ документации):
- знание — это конструкция минимум из трёх элементов, голый узел знания не
  несёт, поэтому его появление — не «новое знание»;
- на момент создания узла о нём ещё никто не знает (нельзя подписаться на
  то, чего нет); исключение — удаление узла без связей.

**Виды элементарных sc-событий** (все наследуются от `ScElementaryEvent`):

| После создания | Перед удалением | Прочее |
|---|---|---|
| `ScEventAfterGenerateConnector` | `ScEventBeforeEraseConnector` | `ScEventBeforeEraseElement` |
| `ScEventAfterGenerateOutgoingArc` | `ScEventBeforeEraseOutgoingArc` | `ScEventBeforeChangeLinkContent` |
| `ScEventAfterGenerateIncomingArc` | `ScEventBeforeEraseIncomingArc` | |
| `ScEventAfterGenerateEdge` | `ScEventBeforeEraseEdge` | |

Направление (incoming/outgoing) задаётся **относительно элемента подписки**:

```
элемент_подписки --arc--> другой        → это outgoing-событие для элемента_подписки
другой --arc--> элемент_подписки        → это incoming-событие
```

`...Connector` ловит и дуги, и рёбра — нужен, когда реакция не зависит от
ориентации. Событие ребра НЕ порождает событий дуг и наоборот.

**Что содержит событие** (`ScElementaryEvent`):
- `GetUser()` — кто инициировал изменение (sc-адрес пользователя);
- `GetSubscriptionElement()` — «ухо», элемент, в окрестности которого
  слушаем;
- `GetTriple()` → `(subscriptionElement, connector, other)` —
  универсальный доступ; у наследников есть удобные геттеры
  (`GetArc`, `GetArcSourceElement`, `GetArcTargetElement`, `GetConnector`…).

**Факты, которые любят спрашивать:**
- события **не записываются** в базу знаний (журнала событий в KB пока нет);
- события **элементарные**; сложных (составных) событий пока нет;
- агента лучше подписывать на **один** тип события (разделять логику);
- порядок вызова агентов, подписанных на одно событие, не гарантируется;
- callback подписки выполняется **в другом потоке** — нужна аккуратность с
  общими данными;
- `before erase` полезен, чтобы успеть прочитать элемент до исчезновения;
  само удаление это событие не отменяет.

**Как подписаться** (низкий уровень):

```cpp
auto sub = context->CreateElementaryEventSubscription<
    ScEventAfterGenerateOutgoingArc<ScType::ConstPermPosArc>>(
        nodeAddr,
        [](auto const & event) { /* ... */ });
```

Конструкторы подписок/событий закрыты: их создают только через
`ScAgentContext` (фасад, чтобы не было небезопасных объектов).

---

## 3. Агентная модель: агент = спецификация + программа

Агенты общаются **не сообщениями, а через общую память**: один пишет в граф,
другие видят изменение как событие. Это «стигмергия»: среда — доска
объявлений. Добавление/удаление агента не ломает остальных; инициация
децентрализована.

**Спецификация агента** (может лежать в KB как SC-code или задаваться в C++):

1. **primary initiation condition** — *класс события* + *элемент подписки*.
   Это ответ на «когда будить агента». Без неё агента не существует.
2. **класс действий** (`action_*`) — что агент умеет решать.
3. **initiation condition** — sc-шаблон, который проверяется после
   пробуждения: «а это точно моё действие, а аргументы на месте?».
4. **result condition** — шаблон проверки результата (сейчас на завершение
   не влияет, задел на верификацию).

**Жизненный цикл:**

```
изменение графа → событие в очереди → пробуждение агента
  → проверка initiation condition (шаблон)
    → действие уже инициировано (arc от action_initiated)
      → DoProgram: читаем аргументы, пишем результат
        → FinishSuccessfully / FinishUnsuccessfully / FinishWithError
```

**Два базовых класса:**

- `ScAgent<TScEvent>` — универсальный: сам решает, какое событие слушать;
  `DoProgram(event, action)`.
- `ScActionInitiatedAgent` — частный и самый частый случай:
  подписан на `ScActionInitiatedEvent` =
  `ScEventAfterGenerateOutgoingArc<ConstPermPosArc>` от узла
  `action_initiated`; фильтрует по классу действия (шаблон по умолчанию).
  `DoProgram(action)`.

То есть наш агент просыпается, когда кто-то (UI, scp-программа, другой
агент) создал дугу `action_initiated -> action`, и класс действия совпал
с `GetActionClass()`.

**Действие (`ScAction`)**:
- аргументы: `GetArgument(1)`/`GetArguments<N>()` (роли `rrel_1..rrel_20`);
- результат: `SetResult(structure)`, `FormResult(...)`, `UpdateResult(...)`;
- состояния: не инициировано → инициировано (выполняется) → завершено;
- завершение: successfully / unsuccessfully / with error;
- `InitiateAndWait(ms)` — инициация с ожиданием (см. Waiters API).

Разница: **событие** — «в мире что-то изменилось», **действие** —
«процесс решения задачи», порождённый событием.

**Ожидание других агентов** — `ScWaiter` / `ScConditionWaiter`
(`CreateEventWaiter<...>(node).Wait(ms)`): подождать событие, не блокируя
всю машину; удобно, когда один агент вызывает действие другого и ждёт
результат.

**Регистрация** — модуль:

```cpp
SC_MODULE_REGISTER(BankProcessingModule)
    ->Agent<SearchAccountsWithCurrencyAgent>()
    ->Agent<SearchBankBorrowersAgent>();
```

Модуль подписывает агентов при старте памяти и отписывает при остановке.
Спецификация бывает:
- **статическая** — всё в C++ (переопределяем геттеры) — наш случай;
- **динамическая** — в KB, через `->AgentBuilder<T>(implKeynode)->FinishBuild()`;
- **полудинамическая** — часть в KB, часть в коде.

---

## 4. Наша лаба: одна задача — две реализации

### 4.1. Платформонезависимая (SCP, `lab3/scp/`)

- `sc_agent_for_searching_bank_borrowers.scs` — абстрактный sc-агент:
  ```
  <- abstract_sc_agent;
  => nrel_primary_initiation_condition:
       (sc_event_after_generate_outgoing_arc => action_initiated);
  => nrel_sc_agent_action_class: action_search_bank_borrowers;
  => nrel_initiation_condition_and_result: (..condition => ..result);
  => nrel_inclusion: ... platform_independent_abstract_sc_agent
       <= nrel_sc_agent_program: { agent_program..., program... };
  ```
- `agent_program_for_searching_bank_borrowers.scs` — «обвязка» агента:
  получает из события `.._event` и `.._incoming_arc`, находит действие
  (`searchElStr3` по дуге), читает `rrel_1` (`searchElStr5`), вызывает
  основную программу (`call`), ждёт (`waitReturn`), пишет
  `action -> nrel_result: result` (`genElStr5`) и ставит
  `action_finished_successfully` / `action_finished` (`genElStr3`).
- `program_for_searching_bank_borrowers.scs` — сам алгоритм обхода графа
  (проверка, что аргумент — банк; поиск кредитов банка; поиск заёмщиков;
  накопление результата).
- `ui_menu_for_searching_bank_borrowers.scs` — команда интерфейса:
  по нажатию создаёт `action_search_bank_borrowers` с `rrel_1` = банк и
  дугу `action`. Именно это и есть «инициатор» события.

### 4.2. Платформозависимая (C++, `lab3/problem-solver/bank-processing-module/`)

- `bank_processing_module.cpp` — `SC_MODULE_REGISTER` c двумя агентами.
- `keynodes/bank_keynodes.hpp` — `ScKeynode`-константы
  (`action_search_bank_borrowers`, `nrel_has_owner`, `nrel_has_borrower`,
  `nrel_result`, `concept_bank_client` и т. д.): статические объекты,
  находятся по системному идентификатору.
- `agent/search_bank_borrowers_agent.hpp/.cpp`:
  - `GetActionClass()` → `BankKeynodes::action_search_bank_borrowers`;
  - `DoProgram(ScAction & action)`:
    - `action.GetArguments<1>()` — банк; если пусто —
      `m_logger.Error(...)` + `action.FinishWithError()`;
    - `GenerateStructure()` + `result.Append(concept_bank_client)`;
    - `CreateIterator5(..., nrel_has_owner)` — кредиты банка;
    - вложенный `CreateIterator5(..., nrel_has_borrower)` — заёмщики;
    - дедупликация `result.Has(...)`;
    - `action.SetResult(result); return action.FinishSuccessfully();`.
- `agent/search_accounts_with_currency_agent.*` — то же для
  «счета банка в валюте»: два аргумента, `nrel_belongs_to_bank`,
  `nrel_has_currency`.
- `test/*.cpp` — `ScMemoryTest`, `m_ctx->SubscribeAgent<T>()`, генерация
  банка/кредитов/связей, затем `action.InitiateAndWait()` и проверки:
  `IsFinishedSuccessfully()`, содержимое результата через итераторы,
  отсутствие дублей. Тест на ошибку: действие без аргумента →
  `IsFinishedWithError()`.

### 4.3. Цепочка целиком (это и есть «объяснить технологию»)

```
пользователь жмёт «Найти заёмщиков банка»
   → ui_menu создаёт действие action_search_bank_borrowers (+ rrel_1 банк)
   → появляется дуга action_initiated -> action
   → sc-memory публикует sc_event_after_generate_outgoing_arc
   → машина будит всех подписчиков этого события
   → наш агент проверяет: действие моего класса? аргументы есть?
   → DoProgram обходит граф, формирует sc-structure
   → action -> nrel_result: result; action_finished_successfully
   → UI показывает результат
```

В SCP-варианте ровно та же цепочка, только `DoProgram` — это
scp-программа, которую выполняет scp-интерпретатор.

---

## 5. Чем это отличается от SPADE-лабы (полезное сравнение)

| | SPADE (lab3/spade) | OSTIS sc-machine |
|---|---|---|
| Среда | сообщения XMPP (FIPA ACL) | общая sc-память (граф) |
| Инициация | пришло сообщение → behaviour | изменился граф → sc-событие |
| Связь агентов | явная отправка по адресу JID | неявная: кто-то прочитает изменение |
| Адресация | JID получателя | элемент подписки + класс действия |
| «Контракт» | performative/ontology/protocol | спецификация агента в KB |
| Параллелизм | asyncio, behaviours | поток диспетчера событий, callback в отд. потоке |
| Ожидание | `receive(timeout=10)` | `ScWaiter` / `InitiateAndWait(ms)` |

Ключевое: в SPADE агент знает, **кому** писать; в OSTIS — пишет в мир,
а «кому надо» сами подписаны. Поэтому в OSTIS нельзя «потерять сообщение»:
нет сообщений, есть состояние графа.

---

## 6. Вопросы преподавателя и короткие ответы

**Что такое sc-событие?**
Изменение графа: создание/удаление связи, удаление элемента, изменение
содержимого ссылки. Сигнал, а не запись в KB.

**Почему нет события создания узла?**
Узел без связей не несёт знания; и подписаться на него нельзя — его ещё
не существует. Знание — конструкция из ≥3 элементов.

**Что такое элемент подписки?**
Элемент, в окрестности которого слушаем события (дуги входящие/исходящие,
рёбра, удаление, смена содержимого).

**Как агент узнаёт, что событие — «его»?**
По primary initiation condition (класс события + элемент подписки), затем
по initiation condition (шаблон: класс действия, аргументы).

**Чем arc отличается от edge и от connector?**
Arc — ориентированная связь, edge — нет, connector — общее имя для обоих.
Событие Connector ловит и то, и другое.

**Что такое ключевой узел (keynode)?**
Именованный узел-якорь (`action_*`, `nrel_*`, `concept_*`), который код
находит по системному идентификатору; адреса в коде не хардкодятся.

**Почему результат действия — структура?**
Результат описывает ситуацию (набор фактов), а не одно значение.
`SetResult`/`FormResult` кладут структуру, связанную `nrel_result`.

**Что будет, если два агента подписаны на одно событие?**
Оба будут вызваны; порядок не гарантирован; агенты не должны зависеть
друг от друга.

**Можно ли подписать агента на два события?**
Технически — да, но по документации так делать не надо: разделяйте на
двух агентов. Сложных (составных) событий пока нет.

**Где хранится история событий?**
Нигде: события не пишутся в KB (пока). История действий — это состояние
самого действия (`action_initiated`, `action_finished_*`, `nrel_result`).

**Чем платформонезависимый агент отличается от платформозависимого?**
Первый реализован scp-программой и интерпретируется scp-machine, второй —
C++-кодом в расширении `.so`. Спецификация у обоих одна и та же (в KB).

**Что делает `SC_MODULE_REGISTER`?**
Создаёт модуль, который при инициализации памяти подписывает перечисленных
агентов на их события, а при остановке — отписывает.

**Что такое `ScActionInitiatedAgent`?**
Сокращение для агента, который реагирует на появление дуги от
`action_initiated` и фильтруется по классу действия. Избавляет от ручной
проверки шаблона.

**Почему callback подписки в другом потоке — это важно?**
Обработчик выполняется диспетчером событий; общие данные нужно защищать,
нельзя рассчитывать на порядок и на то, что это «тот же» поток.

**Почему тест «событие» не эмулирует руками?**
Он делает это естественно: `action.InitiateAndWait()` порождает дугу от
`action_initiated`, то есть настоящее событие, на которое подписан агент.
Тест проверяет не «функцию», а поведение агента в событийной модели.

**Почему в scp-агенте две программы (agent_program и program)?**
`agent_program` — обвязка платформы: достать действие из события, проверить
аргумент, вызвать, дождаться, записать результат и статус. `program` —
прикладной алгоритм. Их можно переиспользовать независимо.

---

## 7. Трёхминутный рассказ «у доски»

1. OSTIS — графовая система: знания в sc-памяти, обработка — агентами.
2. Агенты не пересылают сообщения: они меняют общий граф и слушают его
   изменения. Единственные источники событий — создание связи, удаление
   элемента, изменение ссылки.
3. У агента есть спецификация: когда будить (событие + элемент подписки),
   что решать (класс действия), что проверить (шаблоны условия и
   результата). Спецификация — тоже граф в KB; код лишь реализует программу.
4. Инициатор (UI или scp) создаёт действие и дугу от `action_initiated`;
   это событие будит агентов; наш `ScActionInitiatedAgent` проверяет класс
   и аргументы, выполняет обход графа, кладёт структуру в `nrel_result` и
   завершает действие статусом.
5. В лабе это реализовано дважды: scp-программами (платформонезависимо) и
   C++-модулем (платформозависимо). Тесты поднимают sc-память, подписывают
   агента и инициируют действие — то есть проверяют именно событийный
   сценарий.

---

## 8. Шпаргалка по API

```cpp
// Подписка (низкий уровень)
context->CreateElementaryEventSubscription<
    ScEventAfterGenerateIncomingArc<ScType::ConstPermPosArc>>(node, cb);

// Спецификация агента (высокий уровень)
class MyAgent : public ScActionInitiatedAgent {
  ScAddr GetActionClass() const override;   // keynode класса действия
  ScResult DoProgram(ScAction & action) override;
};

// Действие
auto [a1, a2] = action.GetArguments<2>();
action.SetResult(structure);          // или FormResult/UpdateResult
return action.FinishSuccessfully();   // / FinishUnsuccessfully / FinishWithError

// Регистрация
SC_MODULE_REGISTER(MyModule)->Agent<MyAgent1>()->Agent<MyAgent2>();

// Ожидание
auto w = context->CreateEventWaiter<...>(node);
w.Wait(5000);
```

Полезные типы: `ScType::ConstNode`, `ConstNodeClass`, `ConstNodeLink`,
`ConstNodeStructure`, `ConstPermPosArc`, `ConstCommonArc`,
`ConstNodeRole` (`rrel_*`), `ConstNodeNonRole` (`nrel_*`).
