# Вопрос: проверка телеметрии после правок (calpt/calpass/calwhy, CSV)

Двадцать пятый вопрос. Продолжение `docs/QUESTION-AUTOTUNE-TELEMETRY.md`.
Коммит `21be7ad`.

## Что исправлено

1. **JSON STM32:** после `cal` и `cali` добавлены `calpt` (номер точки),
   `calpass`, `calwhy`. `cali` — целевой ток точки в мА, не индекс.
2. **CSV в скетче 2.31:** заголовок и строка получили
   `cal,cal_target_ma,calpt,calpass,calwhy` перед `kl,cmd`.
3. **`panel-full.html`:** тот же хвост, добавлены недостающие
   `sp,st,swant_a,sint,wp_a,ff_a,tfr,uok,ubs,wtx,wdr` — набор колонок
   сравнялся со встроенной панелью.
4. **Документ вопроса** исправлен: `cali` — ток точки.

## Вопросы

1. **JSON.** Совпадают ли формат и порядок аргументов для `cal/cali/
   calpt/calpass/calwhy`? Типы `%u`/`%lu` соответствуют `calx_idx`,
   `calx_pass`, `calx_fail`?
2. **CSV.** Совпадают ли число и порядок колонок заголовка и строки в
   скетче (81 колонка)? Не сломало ли переименование `cali` →
   `cal_target_ma` совместимость со старыми логами?
3. **`panel-full.html`.** Действительно ли его набор колонок теперь
   совпадает со встроенной панелью, и нет ли расхождения в порядке?
   Отдельно: колонки `cp/ci` подписаны так, а значения идут из
   `cikp/ciki` — это корректно или сдвиг имён?
4. **Буфер.** `sbuf[1024]`, худший кадр ~712 байт; добавление ~40 байт
   не приводит ли к переполнению? Счётчик `tfo` покрывает этот случай?
5. **Совместимость.** Что увидит панель 2.30 с новым JSON; обязательно
   ли прошивать ESP на 2.31, чтобы получить `cal/cali` в CSV?
6. **Что ещё** проверить в телеметрии до первого прогона.

## Материалы

```
https://github.com/sasha271080/sensorless-avtotune/tree/21be7ad
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/Core/Src/mc.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/esp8266/esp8266_ap_sensorless/esp8266_ap_sensorless.ino
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/esp8266/panel-full.html
```

---

```
РОЛЬ: ты инженер по приводам и разработчик прошивки. Проверь телеметрию
после правок: JSON, CSV в скетче, panel-full, буфер кадра.

КОНТЕКСТ
STM32F103C8T6 (клон, 128 КБ flash, 20 КБ RAM, без FPU). Автонастройка:
окно 1 с, 3 окна подряд, 5 fit-точек 600/900/1200/1500/1800 мА и 2
контрольные 1050/1650, таймаут 60 с, FAIL с причиной, модель в контур
только после PASS, AS с проверкой CRC.
В коммите 21be7ad: в JSON после cal и cali добавлены calpt (номер точки),
calpass, calwhy; cali — целевой ток в мА. В CSV скетча и panel-full
добавлены cal, cal_target_ma, calpt, calpass, calwhy перед kl,cmd;
panel-full дополнен полями sp,st,swant_a,sint,wp_a,ff_a,tfr,uok,ubs,wtx,wdr.
Буфер кадра sbuf[1024], худший кадр ~712 байт, счётчик tfo.

ПРОВЕРЬ
1. JSON: формат и порядок аргументов cal/cali/calpt/calpass/calwhy;
   типы %u/%lu соответствуют calx_idx, calx_pass, calx_fail?
2. CSV: число и порядок колонок заголовка и строки (81)? Не сломало ли
   переименование cali -> cal_target_ma старые логи?
3. panel-full: набор колонок совпадает со встроенной панелью, порядок
   верный? cp/ci против cikp/ciki — корректно или сдвиг имён?
4. Буфер: 1024 байта, добавление ~40 байт — нет ли переполнения?
   Покрывает ли его tfo?
5. Совместимость: что увидит панель 2.30 с новым JSON; обязательно ли
   прошивать ESP на 2.31?
6. Что ещё проверить в телеметрии до первого прогона.

МАТЕРИАЛЫ
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/Core/Src/mc.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/esp8266/esp8266_ap_sensorless/esp8266_ap_sensorless.ino
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/21be7ad/esp8266/panel-full.html

ФОРМАТ
- По пунктам: «корректно / оговорка / дефект» + строки.
- Дефекты — с минимальным патчем.
- Что обязательно до первого прогона.
```
