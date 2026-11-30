# Єдиний набір модуля — спільний скрипт

Пункт 5 воріт (K154, K158): кожен модуль має однаковий набір — роадмап із кінцевими цілями, журнал кроків, згенеровані
стан, індекс і граф, перевірку набору, пакет для помічниці. Скрипт один для всіх модулів і живе тут, у бібліотеці
(K75: спільні рішення — з бібліотеки). Народився як скрипт обліку (пілот 1); на копії main обліку `0704eb4` спільна
версія дає ті самі чотири згенеровані файли байт у байт і `MODULE_SET_CHECK=PASS`.

**Стан:** на рев'ю аналітикині (спільне рішення, не звичайний код модуля, K93). Облік на нього ще не переведено.

## Що в модулі

| Файл | Хто пише |
|---|---|
| `scripts/coordination/module_set.py` | копія цього скрипта байт у байт; sha256 — у списку інструментів модуля: запис `id: module_kit_script` з полем `sha256` |
| `coordination/module/module_set.yaml` | помічниця модуля: `module`, `roadmap`, `title_uk`, `pack_purpose`, `boundaries`; за потреби `index_roots`, `risks` |
| роадмап (шлях — у `module_set.yaml`) | помічниця модуля: `can_at_the_end` і кроки з полями моделі портфеля, без стану |
| `coordination/status/step_journal.jsonl` | помічниця модуля, лише дописуванням: `at`, `step`, `to` |
| `coordination/status/current_status.yaml` / `.md`, `coordination/module/index.yaml`, `coordination/module/graph.yaml` | лише `make module-set` |

Приклад `module_set.yaml` (облік):

```yaml
module: forprint_accounting_registry_service
roadmap: coordination/roadmap/accounting_roadmap_v0_2.yaml
title_uk: Стан модуля обліку
pack_purpose: onboarding an assistant to the accounting module
boundaries:
  one_c_copy_read_only: true
  write_to_1c_only_after_the_simulator_on_a_test_copy: K116
index_roots: [app/, scripts/, contracts/, config/, coordination/module/, coordination/plans/,
  coordination/proposals/, coordination/roadmap/, coordination/root_packages/]
```

## Цілі make у модулі

```make
module-set:        ; $(PYTHON) scripts/coordination/module_set.py build
module-set-check:  ; $(PYTHON) scripts/coordination/module_set.py check      # у make check
assistant-handoff-check: ; $(PYTHON) scripts/coordination/module_set.py handoff-check
assistant-pack:    ; $(PYTHON) scripts/coordination/module_set.py pack
```

`--root <тека модуля>` дозволяє запустити скрипт бібліотеки на модулі без копії (для проби перед переходом).

## Копія скрипта (рев'ю аналітикині 30.11 17:55)

- `check`: копія в модулі має той самий sha256, що записаний у списку інструментів модуля (`module_kit_script`).
- `handoff-check`: копія порівнюється з main бібліотеки з дзеркального клону (`FORPRINT_LIBRARY_MIRROR`, за
  замовчуванням `forprint_module_mirrors/forprint_library.git` у runtime — ПРИПУЩЕННЯ: дзеркала заплановані). Інша
  версія в бібліотеці — FAIL «застаріла копія». Немає дзеркала або воно старіше за 36 год — рядок
  `KIT_COPY_VS_LIBRARY=NOT_CHECKED`, не зелене й не червоне (K87). Коренева копія бібліотеки на сервері — з липня,
  тому її не читаємо.

## Перевірка набору (`check`) падає, коли

- немає `module_set.yaml` або в ньому бракує обов'язкового поля;
- немає обов'язкового файла набору або роадмапа;
- копія скрипта не збігається зі sha256 зі списку інструментів (або запису немає);
- у кроці записано `state`, `ready` чи `status` (вони похідні), температура не 1.000–5.000, невідома фаза, основа чи ціль;
- рядок журналу змінено або прибрано (лише дописування), крок без події в журналі;
- згенерований файл не збігається зі свіжою збіркою (перевірка ніколи нічого не виправляє).

Тести — `tests/unit/test_module_kit_module_set.py` (синтетичний модуль).
