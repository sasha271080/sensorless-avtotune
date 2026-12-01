# Вопрос: проверка закрытия трёх дефектов перед первым прогоном

Девятнадцатый вопрос. Продолжение `docs/QUESTION-AUTOTUNE-REVIEW6.md`.
Коммит `45440f1`.

## Что исправлено

1. **`CALX_FIT` теперь входит в `mc_cal_busy()`** — блокировки команд
   не отпускаются на шаге подгонки.
2. **`CALX_FIT` добавлен в проверки режима и снимка защит** — смена
   источника скорости или флагов на этом шаге ловится.
3. **`RP` блокируется на время сбора** — переключить задание с
   виртуального на потенциометр нельзя.
4. **AT отклоняется, если `hw_enable == 0` или `max_enable == 0`**
   (`why=9`) — фиксируются, а не просто запоминаются безопасные флаги.
5. **`calx_trip_seen` ставится безусловно в начале `trip_set()`** —
   в том числе если `mc_trip` уже не `TRIP_NONE`.

## Вопросы

1. **Закрыты ли три дефекта** из предыдущего ревью (FIT в busy, RP,
   обязательные защиты)? Нет ли оставшихся путей смены источника
   скорости (`RP`, `RV`, `RL/RH`) и уставки между окнами?
2. **`why=9`** — корректное место в цепочке проверок AT? Достаточно ли
   `hw_enable` и `max_enable`, или `thermal_enable` тоже требовать в
   первом прогоне?
3. **Снимок конфигурации.** Стоит ли добавить `current_limit_set` и
   `line_voltage` (или пороги UV), или блокировок `CL/UV` достаточно?
4. **`calx_trip_seen` при `t == TRIP_NONE`** — корректно ли, что вызов
   без типа аварии ничего не защёлкивает?
5. **Что осталось критичным** до первого прогона, если закрыть эти
   пункты. Дать итог: можно ли запускать калибровку без `AS`.

## Материалы

```
https://github.com/sasha271080/sensorless-avtotune/tree/45440f1
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Src/mc.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Src/mc_cmd.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Inc/mc.h
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/STM32F103C8TX_FLASH.ld
```

---

```
РОЛЬ: ты инженер по приводам и разработчик прошивки. Проверь, что три
дефекта из прошлого ревью закрыты, и дай итог: можно ли запускать первый
прогон.

КОНТЕКСТ
STM32F103C8T6 (клон, 128 КБ flash, 20 КБ RAM, без FPU). Автонастройка:
окно 1 с, 3 окна подряд, 5 fit-точек 600/900/1200/1500/1800 мА и 2
контрольные 1050/1650, таймаут 60 с, FAIL с причиной, модель в контур
только после PASS, AS с проверкой CRC, zbuf 384.
В коммите 45440f1: CALX_FIT входит в mc_cal_busy и в проверки режима и
снимка; RP блокируется на время сбора; AT отклоняется при выключенных
HW или ME (why=9); calx_trip_seen ставится безусловно в начале trip_set.
Ранее: RS, P, CF, w, WE блокируются; снимок thermal/max/hw/torque;
дрейф скорости 30 об/мин; счётчик rov.

ПРОВЕРЬ
1. Закрыты ли три дефекта? Нет ли путей смены источника скорости или
   уставки между окнами?
2. why=9 в правильном месте? Достаточно ли hw/max или нужен thermal?
3. Добавлять ли current_limit_set и line_voltage в снимок?
4. Корректно ли, что trip_set(TRIP_NONE) не ставит защёлку?
5. Итог: можно ли запускать первый прогон без AS, что осталось критичным.

МАТЕРИАЛЫ
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Src/mc.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Src/mc_cmd.c
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/Core/Inc/mc.h
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/45440f1/STM32F103C8TX_FLASH.ld

ФОРМАТ
- По пунктам: «корректно / оговорка / дефект» + строки.
- Дефекты — с минимальным патчем.
- Итог: да/нет по первому прогону без AS.
```
