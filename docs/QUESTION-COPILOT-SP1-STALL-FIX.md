# QUESTION для GitHub Copilot: проверка фикса «тихого» стола SP1 (soft_start gate)

Репозиторий: https://github.com/sasha271080/sensorless-avtotune, ветка `main`.
Код с фиксом: коммит `fd0b3c4`; `mfw = 0f80d2f-diag2`; сборка `text 99672, data 800, bss 18200`.
ESP-панель: `2.61-sens`, `FRAME_MAX 1400`.
Дата: 11.12.2026.

## Короткая рамка для Copilot

> Репозиторий: https://github.com/sasha271080/sensorless-avtotune (main, код `fd0b3c4`, `mfw=0f80d2f-diag2`).
> Проект: STM32F103C8T6 + ESP8266, SP1 — чистая бездатчиковая модель, мотор 370 Вт. Энкодер и `umv` — только индикаторы, не обратная связь.
>
> Что было: после сброса нагрузки вал стоял (`renc=0`), `umv=0`, `uok2=1`, модель держала 627–715 об/мин, `cur≈0`, `duty=0`, `set=508`; детектор A+D не срабатывал. Диагностика показала `mfw=2eeab59-diag1`, `soft=900`, `stblk=16` — только бит 4 (`soft_start`), `stall=0`, `sthits=0`. Причина: гейт был `if (soft_start)`, а `soft_start` — рампа 0…`PWM_MAX` (900), после старта остаётся 900, поэтому детектор был заблокирован навсегда.
>
> Что исправлено: `if (soft_start)` → `if (soft_start < PWM_MAX)`; `mfw=0f80d2f-diag2`; других порогов не менял. Лог 05-27-51: https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-05-27-51.csv — строки 195–212: при `renc=0`/`umv=0`/`soft=900` было `stblk=16`; после фикса там должно быть `stblk=0`, `stall=1`, `stms→400`, `sthits++`, сброс модели и ток/подхват.
>
> Код: `Core/Src/mc.c:2918-2984` — детектор; `1339-1349` — константы; `2949` — гейт `soft_start`; `2464-2522` — оценщик/`!motoring`; `1376-1474` — `speed_loop`; `4795` — вызов; `2769-2789` — сторож; `4678-4689` — `pot_stop`; `2570-2593` — выбор источника; `2525-2530` — Q3.
> Документы: https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/SP1-STALL-FIX.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/REVIEW-SP1-STALL.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-COPILOT-SP1-STALL.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-AI-SP1-STALL.md, https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-WORKAI-SP1-STALL.md.
> Логи: 05-27-51 (диагностика), 04-08-53 (предыдущий), 03-39-25 (исходный), 03-28-49 (`pot=0`), 03-12-13 (`CL2002`).
>
> Проверь, пожалуйста: 1) корректен ли `soft_start < PWM_MAX` и нет ли ещё булевых ошибок в гейтах; 2) действительно ли после фикса на строках 203–207 снимается блок и срабатывает детектор; 3) достаточно ли реакции (`mc_rpm_est=0`, `rpm_filt_fx=0`, `mc_rpm_meas=0`, `sp_kick_reset=1`) для подачи тока — с учётом того, что `sp_kick_reset` только сбрасывает таймер, а подхват начинается при `mc_rpm_meas<250`; 4) нет ли ложных срабатываний на выбеге/перелёте/обрыве энкодера/мёртвом `umv`; 5) верны ли ожидания по защитам (не `TRIP_ARM`, а восстановление/`TRIP_ISENS`/`TRIP_THERMAL`/`TRIP_OC`); 6) правильно ли сформированы CSV-поля/битовая маска. Нужен разбор с ссылками на строки, возможные диффы и план проверки; код не менять без согласования.

## 1. Наше видение

Лог 05-27-51 снят на диагностической сборке `2eeab59-diag1`. В строках 203–207:

- `renc=0`, `umv=0.00…0.40`, `uok2=1` — вал стоит, датчик жив;
- `rpm=627…715`, `west=613…713`, `set=508` — модель «едет»;
- `cur≈0`, `duty=0`, `iref=0` — контур снял момент;
- `soft=900`, `stblk=16`, `stall=0`, `sthits=0`.

Бит 4 — единственный выставленный: все остальные гейты (режим, задание, скорость, duty, ток, свидетельства остановки, вето) прошли. Причина — не пороги и не старая прошивка, а **неверная трактовка `soft_start`**: это рампа 0…`PWM_MAX`, а не флаг. После завершения она остаётся 900, поэтому `if (soft_start)` был вечно истинным. Исправление — `soft_start < PWM_MAX`; пока рампа идёт, детектор заблокирован, после — работает.

Пороги (`HI=150`, `ENC=30`, `DUTY=45`, `I=200`, `EMF=10`, вето 15, 400 мс) не менял: лог показывает, что они проходят.

## 2. Что просим проверить

1. **Корректность гейта.** `soft_start` действительно достигает `PWM_MAX` и остаётся там? Нет ли режимов, где он сбрасывается/не достигает 900 (пуск, `control_reset`, SP0/SP2), и не станет ли детектор снова заблокирован или, наоборот, сработает во время рампы?
2. **Срабатывание после фикса.** По коду и логу 05-27: после замены бита 4 на `soft_start < PWM_MAX` на строках 203–207 `stblk` должен стать 0 (при `renc=0`, `umv=0`, `uok2=1`, `cur≈0`, `duty=0`, `set=508`, `rpm>150`, `sps=1`). Проверь, не останется ли другой бит (9/10) и не сбросится ли таймер между вызовами 225 Гц.
3. **Реакция.** `mc_rpm_est=0`, `rpm_filt_fx=0`, `mc_rpm_meas=0`, `sp_kick_reset=1`. Проверь блок подхвата: `sp_kick_reset` только сбрасывает `kick_us/kick_hold`; сам подхват начинается на следующем блоке при `mc_rpm_meas < 250`. Достаточно ли этого? Не нужно ли дополнительно взводить `sp_want`/`i_ref_slew` или отдельный `sp_kick_req`? Нет ли гонки/задержки?
4. **Ложные срабатывания.** Нормальный выбег (вал крутится, `umv>1.5 В`), перелёт, обрыв энкодера (`enc_ring_cnt` остаётся ≥2), мёртвый `umv` (`uok2=0`), смещение датчика. Достаточно ли вето `|mc_u_dv|>15`? Не лучше ли требовать `uok2` для вето/признака?
5. **Защиты.** Мы ожидаем: либо мотор снова поедет, либо `TRIP_ISENS`/`TRIP_THERMAL`/`TRIP_OC`; `TRIP_ARM` не ждём, потому что ARM — это `duty>20 %` и ток <0.05 А (обрыв якоря), а заклиненный мотор ток потребляет. Верно ли это?
6. **Телеметрия/CSV.** Проверь соответствие шапки и строки `_flash`/`_sensorless` после добавления `sps,soft,ecnt,mfw,stall,stblk,stms,sthits`; битовую маску `stblk`; `mfw`; `FRAME_MAX 1400`. Нет ли переполнения кадра/сдвига колонок?
7. **Что улучшить.** Если видишь более надёжный вариант (например, отдельный `sp_kick_req`, проверка `uok2` в вето, гистерезис `stall`), дай дифф/псевдокод и обоснование. Не меняй код без согласования.

## 3. Записи

- [05-27-51 — диагностика, `soft=900`, `stblk=16`](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-05-27-51.csv) — строки 195–212.
- [04-08-53 — предыдущий тест](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-04-08-53.csv).
- [03-39-25 — исходный «тихий» стол](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-39-25.csv).
- [03-28-49 — `pot=0`, отдельно](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-28-49.csv).
- [03-12-13 — `CL2002`](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/logs/2026-12-11/telemetry-2026-12-11-03-12-13.csv).
- [SP1-STALL-FIX.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/SP1-STALL-FIX.md) — что внедрено и битовая маска.
- [REVIEW-SP1-STALL.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/REVIEW-SP1-STALL.md) — разбор A–E.
- [QUESTION-COPILOT-SP1-STALL.md](https://github.com/sasha271080/sensorless-avtotune/blob/main/docs/QUESTION-COPILOT-SP1-STALL.md) — предыдущая постановка.
- [Core/Src/mc.c](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Src/mc.c), [Core/Inc/mc.h](https://github.com/sasha271080/sensorless-avtotune/blob/main/Core/Inc/mc.h).

## 4. Ограничения

- SP1 — чистая модель; энкодер и `umv` — только арбитры, не обратная связь.
- SP0/SP2, Q3, `TRIP_ENC` не ломать.
- 128 КБ flash, OTA-загрузчика нет; контроль 225 Гц, телеметрия 10 Гц.
- Код не менять без согласования: нужен анализ, дифф/псевдокод и план проверки.
