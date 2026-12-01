# Вопрос: проверка 2.33 — секреты убраны, отчёт AR свежий

Двадцать седьмой вопрос. Продолжение `docs/QUESTION-AUTOTUNE-PANEL.md`.
Коммит `8639e85`.

## Что исправлено

1. **Публичная копия:** `AP_PASS`, `STA_SSID`, `STA_PASS` пустые — пароль
   точки доступа больше не в исходнике. Локальная копия для прошивки
   хранит их вне Git.
2. **`cmd()` возвращает Promise** — кнопка «Отчёт AR» дожидается отправки.
3. **Свежесть отчёта:** при получении `AR` ESP очищает `calFrame`;
   панель опрашивает `/api/cal` до появления нового кадра (до 3 с) и
   показывает его через `textContent`.
4. **Версия** `2.33-sens`.

## Вопросы

1. **Секреты.** Подтвердите по raw-файлу: `AP_PASS`, `STA_SSID`, `STA_PASS`
   пустые; версия 2.33. Достаточно ли этого, или нужно чистить историю
   git (старый `AP_PASS` остался в прежних коммитах)?
2. **`cmd()`/AR.** Корректен ли Promise-вариант: `await cmd('AR')`,
   затем опрос 150 мс до 3 с, очистка `calLen` на стороне ESP?
3. **Сторона STM32.** Проверьте по `mc.c` коммита `5b495b8`: условия
   `AT` (режим 0, `HW/ME/TE`), `AX` (гасит выход), `AS` (только PASS и
   остановленный мотор) действительно выполняются в прошивке?
4. **RAM ESP8266.** `calFrame[1280]` плюс прежние буферы — реально ли
   хватает кучи? Что смотреть в `ESP.getFreeHeap()` при работе панели?
5. **`X-Cal-Age`/CORS.** Нужен ли `Access-Control-Expose-Headers`, если
   панель всегда same-origin?
6. **Что ещё** проверить до прошивки 2.33.

## Материалы

```
https://github.com/sasha271080/sensorless-avtotune/tree/8639e85
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/8639e85/esp8266/esp8266_ap_sensorless/esp8266_ap_sensorless.ino
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/8639e85/esp8266/panel-full.html
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/5b495b8/Core/Src/mc.c
```

---

```
РОЛЬ: ты инженер по приводам и разработчик прошивки. Проверь 2.33:
секреты убраны из публичной копии, отчёт AR показывается только свежим.

КОНТЕКСТ
STM32F103C8T6 (клон, 128 КБ flash, 20 КБ RAM). Автонастройка: окно 1 с,
3 окна подряд, 5 fit-точек 600/900/1200/1500/1800 мА и 2 контрольные
1050/1650, таймаут 60 с, FAIL с причиной, модель в контур только после
PASS, AS с проверкой CRC. ESP8266 — мост UART/Wi-Fi и панель.
В коммите 8639e85: AP_PASS, STA_SSID, STA_PASS в публичной копии пустые;
cmd() возвращает Promise; при AR ESP очищает calFrame, панель опрашивает
/api/cal до 3 с и показывает textContent; версия 2.33-sens.

ПРОВЕРЬ
1. Секреты: AP_PASS/STA_SSID/STA_PASS пустые по raw; версия 2.33?
   Нужна ли чистка истории git (старый AP_PASS в прежних коммитах)?
2. cmd()/AR: корректен ли Promise-вариант и опрос 150 мс до 3 с?
3. Сторона STM32 (mc.c 5b495b8): условия AT (режим 0, HW/ME/TE), AX
   (гасит выход), AS (PASS и останов) реально проверяются?
4. RAM ESP8266: хватает ли кучи с calFrame[1280]? Что смотреть в heap?
5. X-Cal-Age/CORS: нужен ли Expose-Headers при same-origin?
6. Что ещё проверить до прошивки 2.33.

МАТЕРИАЛЫ
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/8639e85/esp8266/esp8266_ap_sensorless/esp8266_ap_sensorless.ino
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/8639e85/esp8266/panel-full.html
https://raw.githubusercontent.com/sasha271080/sensorless-avtotune/5b495b8/Core/Src/mc.c

ФОРМАТ
- По пунктам: «корректно / оговорка / дефект» + строки.
- Дефекты — с минимальным патчем.
- Что обязательно до прошивки.
```
