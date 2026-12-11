# REVIEW: беспроводная прошивка STM32 + ESP8266 (Blue Pill + D1 mini)

Дата: 11.12.2026. Проект: STM32F103C8T6 (Blue Pill) + ESP8266 (Wemos D1 mini, 4 МБ).
Разобраны: [`Core/Src/mc_wifi.c`](../Core/Src/mc_wifi.c:1), [`Core/Inc/mc_wifi.h`](../Core/Inc/mc_wifi.h:1),
[`esp8266/esp8266_ap_sensorless.ino`](../esp8266/esp8266_ap_sensorless.ino:1),
а также исходники Open Inverter: `stm32-sine`, `libopeninv`, `esp8266-web-interface` (внешние, по коду).

---

## 0. Прямой ответ

**С текущим подключением (только UART TX/RX + питание, без BOOT0/NRST) прошить STM32
по воздуху МОЖНО — но только с кастомным загрузчиком в flash. Системный (ROM)
загрузчик недоступен.**

Разбор по вариантам:

| Вариант | Доп. провода | Резисторы | BOOT0/NRST | Правки прошивки | Надёжность |
|---|---|---|---|---|---|
| **ROM bootloader (системный)** | нет | нет | **нужен BOOT0=1 при reset** | нет | — **недоступен без BOOT0** |
| **Кастомный serial-bootloader** (как Open Inverter `/fwupdate`) | **нет** (тот же UART) | нет | не нужен | нужен загрузчик 4 КБ + команда в приложении | средняя (кирпич только при порче самого загрузчика) |
| **SWD bit-bang из ESP** (как Open Inverter `/swd/*`) | **2** (SWCLK/SWDIO) | нет | не нужен | только код ESP | высокая (работает даже с «мёртвым» приложением) |

Итог: **«два провода, без резисторов» = кастомный serial-bootloader по существующему
UART.** Именно так и сделано у Open Inverter для штатного «Firmware Update» — вход в
загрузчик выполняется **программно**, командой `reset` по UART, а не ножкой BOOT0.

Цена кастомного загрузчика (сказано прямо):
- занимает первые **4 КБ** flash (0x08000000…0x08000FFF), приложение сдвигается на
  `0x08001000` (у Open Inverter ровно так: `rom ORIGIN = 0x08001000, LENGTH = 120K`);
- один раз загрузчик надо залить **через ST-Link** (первый раз — по проводу);
- приложение обязано уметь «попросить загрузчик» (магия + `NVIC_SystemReset()`);
- если испортится **сам загрузчик** — только ST-Link (приложение брик восстанавливается
  загрузчиком по воздуху).

---

## 1. Факты о текущем подключении (проверено по коду)

### 1.1. Скорость UART — рассинхрон!
- STM32: [`WIFI_BAUD = 230400u`](../Core/Inc/mc_wifi.h:30) (8-N-1, [`mc_wifi.c:62`](../Core/Src/mc_wifi.c:62)).
- ESP верхнего уровня [`esp8266/esp8266_ap_sensorless.ino:107`](../esp8266/esp8266_ap_sensorless.ino:107) — **`LINK_BAUD = 460800`** → **не совпадает с STM32**.
- ESP в подпапке [`esp8266_ap_sensorless/...ino:143`](../esp8266/esp8266_ap_sensorless/esp8266_ap_sensorless.ino:143) и `_flash` — `LINK_BAUD = 230400` → **совпадает**.
- Также [`esp8266_ap_dashboard.ino:102`](../esp8266/esp8266_ap_dashboard.ino:102) = 460800.

**Действие:** привести верхнеуровневый `esp8266_ap_sensorless.ino` (и `_dashboard`) к
`LINK_BAUD 230400`, либо поднять `WIFI_BAUD` до 460800 в обоих местах. Сейчас верхний
файл с STM32 не «заговорит».

### 1.2. Пины ESP
ESP использует `Serial.swap()` → **UART0 на GPIO13 (RX/D7) и GPIO15 (TX/D8)**
([`esp8266_ap_sensorless.ino:1876`](../esp8266/esp8266_ap_sensorless.ino:1876)). Значит
штатные GPIO1/3 заняты USB, а **свободны** D1(GPIO5), D2(GPIO4), D5(GPIO14),
D6(GPIO12), D0(GPIO16). Это ровно те GPIO4/GPIO5, которые Open Inverter использует
под SWD (`swd_clock_pin=4`, `swd_data_pin=5`).

### 1.3. STM32 — размер flash
Код считает `flash_ok = (размер flash ≥ 128 КБ)` ([`mc.c:4905`](../Core/Src/mc.c:4905))
и хранит конфиг/модель в 0x0801FC00 / 0x0801F800. На **честном** F103C8 (64 КБ) этих
страниц нет → конфиг не сохраняется. Для OTA важно знать фактический размер: сдвиг
приложения на 0x08001000 при 64 КБ даёт всего ~60 КБ под приложение — проверить,
влезет ли (`arm-none-eabi-size`).

---

## 2. Как это делает Open Inverter (по исходникам)

У ESP-прошивки Open Inverter — **два независимых механизма**.

### 2.1. Штатный «Firmware Update» — кастомный serial-bootloader
Файл `esp8266-web-interface.ino`, функция `handleUpdate()` (эндпоинт `/fwupdate`):
```
Serial.begin(115200, SERIAL_8N2);          // bootloader ждёт 8-N-2
Serial.print("reset\r\n");                  // команда ПРИЛОЖЕНИЮ
int ver = waitForBootloaderChar("2S", 3000); // ждём ответ загрузчика: '2'(v2) или 'S'(v1)
Serial.write(0xAA);                          // магия для v2
Serial.write((uint8_t)pages);                // число страниц по 1024 Б
... затем по страницам: буфер 1024 Б → CRC32 → 'C' → CRC → 'P'/'D'/'E'/'T'
Serial.begin(115200, SERIAL_8N1);            // вернуть рабочий режим
```
Вывод: приложение принимает `reset` и **программно уходит в загрузчик**; загрузчик живёт
в первых 4 КБ (`stm32_sine.ld`: приложение на `0x08001000`), общается по UART
(115200 8-N-2), пишет по 1 КБ с CRC32. **BOOT0/NRST не используются вообще.**

### 2.2. Бонус: прямой SWD-программист из ESP
`esp8266-web-interface.ino` подключает `src/arm_debug.h` (реализация
`scanlime/esp8266-arm-swd` — бит-банг **SWD** на GPIO4/GPIO5) и RAM-стаб
`src/flashloader/stm32x.s` (запись полуслов в FLASH_CR/FLASH_SR). Эндпоинты
`/swd/begin|halt|reset|hex|bin|mem/flash` умеют: halt ядра, unlockFlash, erase, залить
`flashloaderSRAM()`, писать через SRAM-буфер, `flashloaderRUN()`, reset. Проверка входа:
`swd.begin()` читает `IDCODE`, `/swd/uid` читает 96-битный UID F103 (0x1FFFF7E8).

Вывод: второй путь — **не загрузчик, а SWD**: ядро останавливается по SWD и flash
пишется напрямую. Нужны 2 провода (SWCLK/SWDIO) + GND, резисторы не нужны, BOOT0/NRST
не нужны. Работает даже если приложение «окирпичено».

**Что повторяем здесь:** под текущее подключение (только UART) — путь 2.1
(кастомный загрузчик). Если готовы добавить 2 провода — путь 2.2 (SWD) проще по софту
STM32 и надёжнее.

---

## 3. Вариант A (рекомендую): кастомный serial-bootloader по UART

### 3.1. Раскладка flash
```
0x08000000 .. 0x08000FFF  bootloader (4 КБ, страница 0)
0x08001000 .. 0x0801EFFF  приложение        (120 КБ)
0x0801F800 .. 0x0801FBFF  калибровка модели (CAL2)   <- уже так
0x0801FC00 .. 0x0801FFFF  конфиг (Cfg_t)             <- уже так
```
Загрузчик **никогда** не трогает последние 2 страницы (конфиг/калибровка) — иначе
потеряются настройки при обновлении. Протокол пишет только диапазон приложения.

### 3.2. Правка скрипта линковки приложения
Файл [`STM32F103C8TX_FLASH.ld`](../STM32F103C8TX_FLASH.ld:1) (CubeIDE):
```ld
/* было */  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 64K   /* или 128K */
/* стало */ FLASH (rx) : ORIGIN = 0x08001000, LENGTH = 120K
```
и поднять векторную таблицу приложения (`SCB->VTOR = 0x08001000` в начале `main()` /
`SystemInit`), иначе прерывания уйдут в загрузчик.

### 3.3. Загрузчик (первая страница, отдельный проект/бинарь)
Скелет (libopencm3 или bare-metal HAL, линковка на 0x08000000, размер ≤4 КБ):
```c
/* bootloader.c — живёт в 0x08000000, запускается на КАЖДОМ reset (BOOT0=0) */
#define APP_ADDR      0x08001000u
#define MAGIC_ADDR    ((volatile uint32_t *)0x20004FFCu)  /* RAM, вне .bss загрузчика */
#define BOOT_MAGIC    0xB00710ADu

typedef void (*app_t)(void);

static void jump_to_app(void)
{
  uint32_t sp = *(volatile uint32_t *)APP_ADDR;
  uint32_t pc = *(volatile uint32_t *)(APP_ADDR + 4u);
  if ((sp & 0xFFF00000u) != 0x20000000u) return;   /* битый вектор — не прыгаем */
  __set_MSP(sp);
  SCB->VTOR = APP_ADDR;
  ((app_t)pc)();
}

int main(void)
{
  /* 1. Включить тактирование, USART (напр. USART3 PB10/PB11), настроить 115200 8-N-2 */
  /* 2. Решить, остаёмся ли в загрузчике: */
  if (*MAGIC_ADDR != BOOT_MAGIC)
  {
    /* Обычный запуск: приложение не просило обновление */
    jump_to_app();
  }
  *MAGIC_ADDR = 0;                 /* сбросили запрос */
  /* 3. Update-сессия (протокол Open Inverter, см. 2.1): */
  uart_puts("2");                  /* версия 2 -> ESP шлёт 0xAA */
  if (uart_getc() != 0xAA) jump_to_app();
  uart_puts("S");
  uint8_t pages = uart_getc();
  uint32_t addr = APP_ADDR;
  for (uint8_t p = 0; p < pages; p++)
  {
    uart_puts("P");                            /* просим страницу */
    uart_read(page, 1024);                     /* 1024 Б */
    flash_page_erase(addr);
    flash_write_halfwords(addr, page, 1024);
    uart_puts("C");                            /* просим CRC32 */
    uint32_t crc;
    uart_read(&crc, 4);
    if (crc != crc32(page, 1024)) { uart_puts("E"); continue; }
    uart_puts("P");                            /* страница ок */
    addr += 1024;
  }
  uart_puts("D");                              /* готово */
  jump_to_app();
}
```
Ключевое: `MAGIC_ADDR` — фиксированный адрес RAM, который загрузчик **не** обнуляет в
своём startup (иначе магия исчезнет). RAM-содержимое переживает тёплый `NVIC_SystemReset`.

### 3.4. Правка приложения: команда входа в загрузчик
В [`Core/Src/mc_cmd.c`](../Core/Src/mc_cmd.c:1), рядом с другими командами:
```c
/* BL — перейти в загрузчик для обновления прошивки по воздуху.
   Только при остановленном моторе: снимаем ШИМ, пишем магию, сбрасываемся. */
if (match(buf, len, "BL", 2))
{
  if (mc_inverter_on || mc_cal_busy()) return;
  TIM1->CCR1 = 0;
  TIM1->BDTR &= ~TIM_BDTR_MOE;      /* ключ закрыт аппаратно */
  *(volatile uint32_t *)0x20004FFCu = 0xB00710ADu;  /* тот же MAGIC_ADDR */
  NVIC_SystemReset();
  return;
}
```
ESP шлёт `BL\r\n` (или, как Open Inverter, `reset\r\n`) и переключается на 8-N-2.

### 3.5. ESP-прошивальщик (порт `handleUpdate` Open Inverter)
В [`esp8266_ap_sensorless.ino`](../esp8266/esp8266_ap_sensorless.ino:1) добавить
страницу `/update` (ESP OTA, см. п.5) и эндпоинт `/fwupdate` для STM32:
```cpp
static uint32_t crc32_word(uint32_t crc, uint32_t data){
  crc ^= data;
  for(int i=0;i<32;i++) crc = (crc&0x80000000)?(crc<<1)^0x04C11DB7:(crc<<1);
  return crc;
}
static uint32_t crc32(uint32_t* d, uint32_t n, uint32_t crc){ for(uint32_t i=0;i<n;i++) crc=crc32_word(crc,d[i]); return crc; }

static int waitChar(const char* set, unsigned ms){
  unsigned long t=millis();
  while(millis()-t<ms){ if(Serial.available()){ int c=Serial.read();
    for(const char* p=set;*p;p++) if((char)c==*p) return c; } delay(1); }
  return -1;
}

static void handleFwUpdate(){
  if(!server.hasArg("step")||!server.hasArg("file")){ server.send(500,"application/json","{\"error\":\"BAD ARGS\"}"); return; }
  size_t PAGE=1024; int step=server.arg("step").toInt();
  File f=SPIFFS.open(server.arg("file"),"r");
  if(!f){ server.send(404,"application/json","{\"error\":\"no file\"}"); return; }
  int pages=(f.size()+PAGE-1)/PAGE;
  if(step==-1){
    Serial.begin(115200, SERIAL_8N2); delay(10);
    while(Serial.available()) Serial.read();
    Serial.print("reset\r\n");                       /* команда приложению STM32 */
    int ver=waitChar("2S",3000);
    if(ver<0){ server.send(500,"application/json","{\"error\":\"no bootloader\"}"); f.close(); return; }
    if(ver=='2'){ Serial.write(0xAA); if(waitChar("S",1500)<0){ server.send(500,"application/json","{\"error\":\"no S\"}"); f.close(); return; } }
    Serial.write((uint8_t)pages);
    if(waitChar("P",2000)<0){ server.send(500,"application/json","{\"error\":\"no P\"}"); f.close(); return; }
  } else {
    f.seek(step*PAGE); char buf[PAGE]; size_t n=f.readBytes(buf,PAGE);
    while(n<PAGE) buf[n++]=(char)0xff;
    uint32_t crc=crc32((uint32_t*)buf,PAGE/4,0xffffffff);
    while(Serial.available()) Serial.read();
    Serial.write((const uint8_t*)buf,PAGE);
    int res=waitChar("CTE",2500);
    if(res=='C'){ Serial.write((const uint8_t*)&crc,4); res=waitChar("PDET",3000); }
    if(res=='P'){ server.send(200,"application/json","{\"message\":\"page ok\",\"pages\":"+String(pages)+"}"); f.close(); return; }
    if(res=='D'){ Serial.begin(115200, SERIAL_8N1); server.send(200,"application/json","{\"message\":\"done\"}"); f.close(); return; }
    server.send(500,"application/json","{\"error\":\"page fail\"}"); f.close(); return;
  }
  server.send(200,"application/json","{\"message\":\"reset\",\"pages\":"+String(pages)+"}");
  f.close();
}
// в setup(): server.on("/fwupdate", handleFwUpdate);
```
`.bin` (не `.hex`) кладётся в SPIFFS (страница загрузки → `/edit`), затем постранично
уходит в STM32. CRC32 — тот же полином STM32 (`0x04C11DB7`).

---

## 4. Вариант B: SWD bit-bang из ESP (2 доп. провода)

Как у Open Inverter (`/swd/*`):
- ESP: SWCLK → **GPIO4 (D2)**, SWDIO → **GPIO5 (D1)**, GND → GND STM32.
- STM32: SWCLK = **PA14**, SWDIO = **PA13** (свободны в этом проекте; проверить, что не
  переиспользованы), + GND.
- Софт: порт `arm_debug` (SWD) + `flashloader` (RAM-стаб) на ESP; эндпоинт, который
  заливает `.bin` с 0x08000000.

Плюсы: не нужны BOOT0/NRST и резисторы; работает с любым приложением и даже с пустым
чипом. Минус: +2 провода и больше кода на ESP. Для этого проекта — **хорошая опция**,
т.к. GPIO4/GPIO5 свободны.

---

## 5. Системный (ROM) загрузчик F103C8 — почему не подходит

- Вход в ROM-bootloader — **только** по `BOOT0=1` (и `BOOT1=0`) в момент reset (AN2606).
  Программного входа, как на F4/F7 (нет регистра boot-mode), у F1 **нет**.
- Без подведённого BOOT0 ROM-загрузчик недостижим → для OTA не годится.
- Для справки (если однажды заведёте BOOT0): AN2606 для STM32F10xxx даёт USART1/2/3
  (USART3 = PB10/PB11 — как раз ваши), протокол **AN3155**, кадр **8E1**, авто-скорость
  (по умолчанию 115200), команды `0x7F` init, `0x01` GetVersion, `0x02` GetID,
  `0x31` WriteMemory, `0x43` Erase и т.д. Приложение — на `0x08000000`.
- `.bin` шить можно; при обрыве питания посреди записи приложение будет битым → нужен
  CRC/валидность, иначе загрузчик не должен прыгать в приложение (иначе брик до
  перезаписи по проводу).

---

## 6. ESP8266 OTA (прошивка самого ESP)

Сейчас в вашем `.ino` OTA **нет** — добавить (4 МБ хватает с большим запасом):
```cpp
#include <ESP8266HTTPUpdateServer.h>
#include <ArduinoOTA.h>
ESP8266HTTPUpdateServer updater;
// setup():
updater.setup(&server, "/update", "admin", "admin");   // веб-страница + пароль
ArduinoOTA.setHostname("sensorless");
ArduinoOTA.setPassword("admin");                        // пароль обязателен
ArduinoOTA.begin();
// loop():
ArduinoOTA.handle();
```
- Веб: `http://<ip>/update` — загрузка `.bin` ESP. Пароль обязателен (AP открыт/слабый).
- ArduinoOTA: `espota.py -i <ip> -a <pass> --file firmware.bin`.
- Сбой OTA: OTA пишет в «второй» слот и переключается только при успехе; при обрыве —
  грузится прежняя прошивка. Полное восстановление — по USB (`esptool.py`).
- **Одна страница для двух чипов:** разделить кнопки: «Прошить ESP» → `/update`
  (штатный `HTTPUpdateServer`), «Прошить STM32» → `/fwupdate` (ваш эндпоинт) или `/swd`.
  Не путать потоки: ESP-обновление идёт по Wi-Fi (TCP), STM32 — по UART/SWD.

---

## 7. Резисторы / BOOT0 / NRST — что обязательно

Под выбранные варианты:
- **Serial-bootloader (A):** резисторы и BOOT0/NRST **не нужны вообще**. Только текущий UART.
- **SWD (B):** резисторы **не обязательны** (Open Inverter соединяет напрямую), но
  **желательны** последовательные 22–100 Ω на SWCLK/SWDIO — гасят звон на длинных
  проводах. BOOT0/NRST не нужны.
- **Прямой GPIO ESP → BOOT0** (если когда-нибудь захотите ROM-bootloader): допустимо,
  у BOOT0 внутренний pulldown, ESP тянет push-pull 3.3 В. Но при этом для входа в
  ROM-bootloader всё равно нужен ещё и **reset с BOOT0=1**, т.е. управляемый NRST.
- **Прямой GPIO ESP → NRST:** **нельзя напрямую** push-pull — NRST open-drain с
  внутренней подтяжкой, а на линии висит ST-Link/кнопка. Нужен либо **open-drain**
  выход ESP, либо последовательный резистор 100–330 Ω, либо транзистор. Причём для
  ROM-bootloader нужна и синхронная работа BOOT0+NRST — это уже «резисторы и логика»,
  чего вы как раз избегали.

Вывод: под «без резисторов» подходит только вариант A (UART) — и он же не требует
BOOT0/NRST.

---

## 8. Риски и план проверки

### Риски
- **Потеря настроек.** Загрузчик и приложение не должны писать в 0x0801F800/0x0801FC00
  (CAL2/Cfg). Проверить карту линковки: приложение не должно заходить за 0x0801EFFF.
- **Брик загрузчика.** Обновление самого загрузчика по воздуху — опасно; держать
  резервный .bin и ST-Link под рукой.
- **Магия в RAM.** Загрузчик обязан читать `MAGIC_ADDR` до обнуления RAM в своём startup;
  иначе «загрузчик не отвечает». Проверить сгенерированный startup/`.bss`.
- **Скорость/формат.** Обычная линия 8-N-1 230400; обновление — 8-N-2 115200. Не забыть
  вернуть 8-N-1 после `D` (иначе телеметрия «умрёт»).
- **Питание.** Blue Pill и ESP питаются от общей шины; во время записи flash не должно
  быть просадок (OTA ESP + Wi-Fi + запись flash = пиковый ток). Добавить по 100 нФ/10 мкФ
  у обоих, при возможности — отдельный стабилизатор на ESP.
- **Размер flash.** На честном C8 (64 КБ) приложение не влезет в 60 КБ — проверить
  `arm-none-eabi-size` до включения OTA.

### План проверки
1. **Загрузчик отдельно (по проводу).** Залить bootloader (ST-Link) в 0x08000000,
   приложение (ST-Link) в 0x08001000. Убедиться, что без магии идёт прыжок в приложение
   (телеметрия по UART 8-N-1 230400 жива).
2. **Вход в загрузчик.** Команда `BL` → загрузчик отвечает `2`/`S`. Замерить задержку
   ответа, проверить 8-N-2 115200.
3. **Обновление.** С `BL` залить тестовый `.bin` (мигающий светодиод/версия), проверить
   CRC по страницам, `D`, авто-возврат в приложение и восстановление телеметрии.
4. **Обрыв.** Обесточить ESP в середине записи. Проверить: приложение либо старое
   (если страницы ещё не тронуты), либо загрузчик не прыгает (CRC не сошёлся) и ждёт
   повторной заливки. **Никакого брика без ST-Link.**
5. **Настройки.** После OTA убедиться, что конфиг/калибровка (0x0801F800/0x0801FC00)
   на месте (`CF`-не запускать!).
6. **ESP OTA.** Обновить ESP по `/update` и `espota.py`; проверить пароль и откат при
   обрыве.
7. **(Опция B) SWD.** Собрать `arm_debug`+`flashloader`, залить `.bin` с 0x08000000 по
   SWD на «пустой» чип — проверить чтение `IDCODE`/`UID`.

### Критерии успеха
- Приложение стартует и держит телеметрию 8-N-1 230400 после обычного reset.
- По команде `BL` STM32 уходит в загрузчик, обновление проходит постранично с CRC, `D`,
  возврат в приложение; телеметрия восстанавливается.
- Настройки/калибровка не пострадали.
- Обрыв питания в процессе не приводит к необратимому брикy (ST-Link не нужен для
  восстановления приложения).

---

## 9. Итог

1. **Без BOOT0/NRST и без резисторов OTA возможна** — но **не через ROM-bootloader**, а
   через **кастомный serial-bootloader** в первых 4 КБ (вход программный, по команде
   `reset`/`BL`), как в Open Inverter. Это требует: сдвига приложения на 0x08001000,
   одного раза ST-Link для заливки загрузчика и команды в приложении.
2. **Open Inverter** делает именно так (плюс есть бонусный путь — прямой SWD bit-bang из
   ESP на GPIO4/5, 2 доп. провода, без BOOT0/NRST и резисторов).
3. **Если добавите 2 провода SWCLK/SWDIO** — получите самый надёжный вариант (работает с
   «мёртвым» приложением), код можно портировать из `esp8266-web-interface` почти как есть.
4. **Сначала исправьте рассинхрон скорости UART** (230400 vs 460800) — иначе верхний
   `esp8266_ap_sensorless.ino` с платой не свяжется вообще.
