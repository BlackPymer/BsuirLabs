# Вариант «Система управления закупками» (Даша)

## Состав

- `spade/` — SPADE-агенты `QueryAgent`/`ClientAgent`, RDF-данные, SPARQL-запросы,
  README и пример ответа `example_output.json`; копия для сдачи — `spade/dasha.zip`.
- `ostis/ostis-lab3.7z` — полный пример ostis-системы с базой знаний и
  SCP/C++-агентами предметной области закупок.

## Что изменено: связи в выходных данных

### SPADE

В JSON-ответ добавлен блок `relations` со связями:

- `pm:belongsToDepartment` — согласующий сотрудник → подразделение;
- `pm:approvedBy` — заявка → согласующий сотрудник;
- `pm:hasSupplier` — товар → поставщик;
- `pm:belongsToCategory` — товар → категория;
- `pm:quantity` — товар → остаток.

У поставщика появились `category`/`categoryName`, у товара —
`supplier`/`category`/`categoryName`, у согласующего — `department`/
`departmentName`/`request`. Пример — `spade/example_output.json`.

### OSTIS

В `ostis-lab3.7z` обновлена SCP-программа
`program_search_supplier_products.scs`: в результирующую sc-структуру теперь
включаются не только товары, количества и категории, но и сами дуги связей:

- `поставщик --nrel_supplies--> товар`;
- `товар --nrel_quantity--> количество`;
- `товар --nrel_product_category--> категория`;
- соответствующие узлы отношений и дуги принадлежности классам
  `concept_product`, `concept_product_category`.

Поэтому результат в sc-web отображается как связный граф, а не набор
изолированных узлов. C++-агент уже формировал такие связи; SCP-реализация
приведена к тому же виду.

## Проверка

SPADE:

```sh
cd spade
.venv/bin/python semantic_spade_agents.py Department_IT Category_IT_Equipment
```

Ожидается `status=ok`, 2 поставщика, 11 связей в `relations`.

OSTIS: после распаковки `ostis-lab3.7z` пересобрать базу знаний:

```sh
cd ostis-lab3
chmod +x install/sc-machine/bin/sc-builder
./install/sc-machine/bin/sc-builder -i repo.path -o kb.bin --clear
```

Если после распаковки потеряны права на запуск, используйте
`bash scripts/start.sh build_kb` или `chmod +x install/sc-machine/bin/*`.

и запустить sc-machine по инструкции примера. SCP-программа проверена на
тестовых сценариях S1 (три товара), S2 (пустой результат), S3 (порог 5,
мышь исключена) и S5 (недопустимый аргумент).
