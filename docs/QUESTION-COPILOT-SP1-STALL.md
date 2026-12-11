# QUESTION для GitHub Copilot: SP1 — «тихий» стол после сброса нагрузки, детектор A+D не сработал

Репозиторий: [`sasha271080/sensorless-avtotune`](https://github.com/sasha271080/sensorless-avtotune), ветка `main`.
Код с детектором: коммит [`2eeab59`](https://github.com/sasha271080/sensorless-avtotune/commit/2eeab59).
Дата: 11.12.2026.

> **Обновление:** диагностика добавлена — `mfw` (`0f80d2f-diag2`), `stall`, `stblk`, `stms`, `sthits`, `soft`, `ecnt`, `sps`; см. [`SP1-STALL-FIX.md`](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/SP1-STALL-FIX.md). По логу 05-27-51 найдено: `soft=900`, `stblk=16` — гейт `if (soft_start)` был вечно истинным, потому что `soft_start` — рампа 0…900. Исправлено на `soft_start < PWM_MAX`; ожидается `stall=1` при стоянке.

## Короткая рамка для Copilot

> Репозиторий: https://github.com/sasha271080/sensorless-avtotune (main, код `2eeab59`).
> Проект: STM32F103C8T6 + ESP8266, SP1 — чистая бездатчиковая модель (энкодер не в контуре), мотор 370 Вт.
>
> Проблема: нагрузил до ~2 А, резко снял нагрузку — вал остановился, но модель держит ~500 об/мин; `iref=0`, `duty=0`, ток ≈0, `trip=0`; `umv=0.00`, `uok2=1`. Новый детектор A+D (`Core/Src/mc.c:2918`) не сбросил модель. Позже был `OF` (`on_sw=2`), но до него уже было `on=1`, `iref=0`, `duty=0`.
>
> Последний лог: https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-04-08-53.csv — конец файла, строки данных 628–633 (в файле 629–634): `rpm=517…526`, `set=523…525`, `west=500…552`, `cur=-0.002…0.105`, `iref=0.000…0.011`, `duty=0.0…0.3`, `on=1`, `uok2=1`, `umv=0.00…-0.10`, `trip=0`.
> Ранее: https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-39-25.csv (строки 1388–1394); `...03-28-49.csv` (`pot=0`, отдельно); `...03-12-13.csv` (`CL2002`).
>
> Код: `Core/Src/mc.c:2918-2984` — детектор A+D; `1339-1349` — константы; `2464-2522` — оценщик и ветка `!motoring`; `1376-1474` — `speed_loop`; `4795` — вызов; `2769-2789` — сторож; `4678-4689` — `pot_stop`; `2570-2593` — выбор источника; `2525-2530` — Q3.
> Документы: https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/SP1-STALL-FIX.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/REVIEW-SP1-STALL.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-AI-SP1-STALL.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-WORKAI-SP1-STALL.md.
>
> Вопрос: почему детектор не сработал? Проверь по коду и логу каждое условие (единицы `duty`/тока/`mc_u_dv`, `soft_start`, `spd_src`, `enc_ring_cnt`, `mc_u_ok`, фильтр `mc_rpm_meas`, таймер 400 мс). Отдельно: могла ли на плате быть старая прошивка (в шапке CSV нет `renc/eq` — ESP старый)? Предложи минимальный дифф: либо исправление условий, либо счётчик/флаг детектора и версию прошивки в телеметрии, чтобы отличать сборки. Нужен разбор, дифф/псевдокод и план проверки; код не менять без согласования.

## 1. Что уже сделано

- SP1 — чистая модель: `spd_src=1`, энкодер в контуре не участвует; Q3/`est_scale`/выбег отключены для SP1.
- Модель от 230 В; `umv` — диагностика, `UO1`, `uval=0`; в модель не вводится.
- Внесены: `SP1_DUTY_LIM_PCT=15`, сторож 2 с, `TE/ME=1`, персистентность режима/UV/UO, подхват, пол 400.
- Коммит `2eeab59`: детектор A+D. Условия: `spd_src==1`, `on`, `!ol`, `!tq`, `!soft_start`, `set>=400`, `rpm_meas>150`, `duty<45` (4.5 %), `|i|<200` (0.24 А); признаки: энкодер (`enc_ring_cnt>=2`, `|rpm_enc|<30`) или ЭДС (`mc_u_ok`, `|mc_u_dv|<10`); вето `|mc_u_dv|>15`; выдержка 400 мс. Реакция: `mc_rpm_est=0`, `rpm_filt_fx=0`, `mc_rpm_meas=0`, `sp_kick_reset=1`.

## 2. Последний тест (04-08-53)

Сценарий: SP1, нагрузка до ~2 А (в логе максимум `cur=2.083 А`, `duty` 6–9 %, `umv` 12–14 В), затем нагрузка резко снята.

Что видно:
- в момент сброса нагрузки модель уходит в перелёт: `rpm 496 → 628 → 675`, ток падает до 0 (нормальный сброс момента при перелёте);
- затем, при `on=1`, `on_sw=1`, в конце: `rpm=517…526`, `west=500…552`, `set=523…525`, `iref=0.000…0.011`, `duty=0.0…0.3`, `cur=-0.002…0.105`, `uok2=1`, `umv=0.00…-0.10`, `trip=0`;
- только потом `on_sw=2` (`OF`) и спад модели 467→110→0.

По условиям детектора эти строки должны давать `stuck=1`: модель >150, set ≥400, duty <45, ток <200, `uok2=1`, `umv≈0`, `on=1`, не OL/TQ. Значит, либо на STM32 **старая прошивка** (детектор не залит), либо одно из условий скрыто блокирует (`soft_start`, `spd_src`, `enc_ring_cnt`, `mc_u_ok`, фильтр, таймер).

Шапка CSV **не содержит** `renc`/`eq`; текущий `_flash`-скетч их пишет. Это признак, что ESP тоже прошит старой версией, а не текущей.

## 3. Код для проверки

- Детектор: [`Core/Src/mc.c:2918-2984`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L2918-L2984).
- Константы: [`mc.c:1339-1349`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L1339-L1349).
- Оценщик/`!motoring`: [`mc.c:2464-2522`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L2464-L2522).
- `speed_loop`: [`mc.c:1376-1474`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L1376-L1474), вызов [`mc.c:4795`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L4795).
- Сторож: [`mc.c:2769-2789`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L2769-L2789).
- `pot_stop`: [`mc.c:4678-4689`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L4678-L4689).
- Выбор источника SP1: [`mc.c:2570-2593`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L2570-L2593).
- Q3 отключён в SP1: [`mc.c:2525-2530`](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c#L2525-L2530).

## 4. Вопросы

1. **Почему детектор не сработал?** Проверь по коду и логу каждое условие; укажи, какое ложно, с точным значением/единицами (`mc_duty` в промилле, `mc_i_meas` в отсчётах 834/А, `mc_u_dv` в дВ, `mc_rpm_meas` — фильтр, `sp1_stall_us` — мкс). Учти, что `soft_start` и `spd_src` в CSV не пишутся.
2. **Могла ли быть старая прошивка?** Если да — как это доказать по телеметрии и как сделать, чтобы это было видно (поле версии/сборки, счётчик срабатываний детектора, флаг `stall` в кадре/CSV). Предложи минимальные правки в `mc.c` и `_flash`-панели, не ломая текущий кадр.
3. **Если детектор активен и условие блокируется** — дай конкретный дифф: где и что поправить; как не сломать SP0/SP2, Q3, `TRIP_ENC`, `TRIP_ISENS`, `sp_kick_reset`, `pot<50`.
4. **Проверь `umv`/`mc_u_ok` на `duty=0`.** В логе `uok2=1`, `umv=0`; годится ли это как признак «вал стоит» или датчик на выбеге врёт? Если нет — как заменить/дополнить.
5. **Проверь реакцию:** после сброса `mc_rpm_est=0`/`rpm_filt_fx=0` контур должен увидеть ошибку и дать ток; подхват — на следующем блоке. Достаточно ли этого, или нужно принудительно взводить `sp_kick_reset`/`mc_i_ref`? Учти, что `sp_kick_reset` только сбрасывает таймер, а подхват начинается при `mc_rpm_meas < 250`.
6. **Тест-план:** стол под нагрузкой, сброс нагрузки, выбег, перелёт, смена задания, `pot=0`, SP2, обрыв энкодера, мёртвый `umv`. Какие логи снимать и какие критерии? Ожидать восстановление или `TRIP_ISENS`/`TRIP_THERMAL`/`TRIP_OC`, но **не** `TRIP_ARM` (ARM требует ток <0.05 А при duty >20 %).
7. **Что добавить в телеметрию** для диагностики: `sp1_stall_cnt`, `stall` (0/1), `soft_start`, `sps`, `renc`, `eq`, версию прошивки. Оцени, что можно добавить без переполнения кадра/панели.

## 5. Записи и документы

- Логи:
  - [05-27-51](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-05-27-51.csv) — диагностика: `soft=900`, `stblk=16`, причина найдена;
  - [04-08-53](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-04-08-53.csv) — предыдущий тест;
  - [03-39-25](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-39-25.csv) — исходный «тихий» стол;
  - [03-28-49](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-28-49.csv) — отдельный случай `pot=0`;
  - [03-12-13](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-12-13.csv) — настройка `CL2002`.
- [SP1-STALL-FIX.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/SP1-STALL-FIX.md) — что уже внедрено.
- [REVIEW-SP1-STALL.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/REVIEW-SP1-STALL.md) — разбор вариантов A–E.
- [QUESTION-AI-SP1-STALL.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-AI-SP1-STALL.md) — постановка для ИИ VS.
- [QUESTION-WORKAI-SP1-STALL.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-WORKAI-SP1-STALL.md) — постановка для WorkAI.
- [AUDIT-SP1-PURE.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/AUDIT-SP1-PURE.md), [REVIEW-SP1-PURE.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/REVIEW-SP1-PURE.md).
- [Core/Src/mc.c](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c), [Core/Inc/mc.h](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Inc/mc.h).

## 6. Ограничения

- SP1 должен остаться чистой моделью: энкодер и `umv` — только индикаторы/арбитры, не обратная связь.
- SP0/SP2 не ломать; Q3 только в SP2.
- 128 КБ flash; OTA-загрузчика пока нет.
- Код не менять без согласования: нужен разбор, дифф/псевдокод и тест-план.
