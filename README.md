# Smart Heating

[![Validate](https://github.com/kdinya/ha-smart-heating/actions/workflows/validate.yml/badge.svg)](https://github.com/kdinya/ha-smart-heating/actions/workflows/validate.yml)
[![Latest release](https://img.shields.io/github/v/release/kdinya/ha-smart-heating?sort=semver)](https://github.com/kdinya/ha-smart-heating/releases) — газовий котел для Home Assistant

Повноцінна інтеграція Home Assistant для керування газовим котлом за кімнатною температурою. Інтерфейс містить графітову панель з помаранчевими акцентами, круговим індикатором температури, кнопками `−/+`, станом котла та метеоданими.

## Можливості

- Створення пристрою через UI Home Assistant.
- Обов'язковий вибір сенсора **температури в кімнаті**.
- Необов'язкові сутності: **перемикач 1**, **перемикач 2**, **вологість у кімнаті**, **температура на вулиці**, **вітер**, **опади**.
- Автоматичне керування перемикачем 1 за гістерезісом.
- Сутність `climate` для котла та сутності `number` для цільової температури й гістерезісу.
- Українські назви та адаптивна Lovelace-картка.
- **JavaScript-картка автоматично копіюється в `/config/www` і додається в Lovelace Resources**.

## HACS

[![Додати до HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kdinya&repository=ha-smart-heating&category=integration)

У HACS відкрийте **Custom repositories**, додайте `kdinya/ha-smart-heating` як **Integration**, встановіть інтеграцію та перезапустіть Home Assistant. Для оновлення через HACS використовуйте релізи GitHub і після оновлення виконайте повний перезапуск Home Assistant.

## Встановлення інтеграції

Для HACS додайте цей репозиторій як custom repository типу **Integration**, встановіть **Smart Heating** і перезапустіть Home Assistant. Для ручного встановлення скопіюйте `custom_components/smart_heating` у каталог `config/custom_components/`.

Під час запуску інтеграція автоматично:

1. подає `www/smart-heating-card.js` через єдиний HACS-style endpoint;
2. після запуску Home Assistant створює або оновлює ресурс типу `JavaScript module`;
3. використовує стандартну адресу `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=1.0.9&build=reference-dashboard-v109-1`.

Цей репозиторій подає картку через canonical HACS-style endpoint `/hacsfiles/ha-smart-heating/smart-heating-card.js`; картка не копіюється в `/config/www` і не реєструється через `/local`.

Додавати ресурс вручну не потрібно. Після оновлення через HACS виконайте **повний перезапуск Home Assistant**, а потім оновіть браузер через `Ctrl+F5`. У розділі `Налаштування → Панелі керування → Ресурси` має з'явитися:

```text
/hacsfiles/ha-smart-heating/smart-heating-card.js?v=1.0.9&build=reference-dashboard-v109-1
```

Якщо раніше були додані старі ресурси `/api/...`, `/local/...` або `/hacsfiles/...`, інтеграція автоматично оновить один ресурс до canonical URL і видалить дублікати.

## Видалення

Спочатку видаліть запис **Smart Heating** у `Налаштування → Пристрої та сервіси`, дочекайтеся завершення видалення та перезапустіть Home Assistant. Інтеграція видалить єдиний Lovelace-ресурс, якщо це був останній запис Smart Heating. Лише після цього видаляйте репозиторій через HACS. Якщо спочатку видалити файли інтеграції через HACS, автоматичне очищення не запуститься; у такому разі ресурс `/hacsfiles/ha-smart-heating/smart-heating-card.js` потрібно видалити вручну в `Налаштування → Панелі керування → Ресурси`.

## Картка

```yaml
type: custom:smart-heating-card
entity: climate.gazovyi_kotel
```

Поле `entity` — сутність клімату, створена інтеграцією. Кнопки змінюють цільову температуру з кроком 0,5 °C.

## Логіка гістерезісу

Котел вмикається, коли кімнатна температура нижча або дорівнює `цільова температура − гістерезіс`, і вимикається, коли досягає цільової температури. Значення цілі: 5–35 °C, гістерезісу: 0,1–5 °C.

## Ліцензія

MIT. Поточна версія: **1.0.9**. Дивіться [CHANGELOG.md](CHANGELOG.md) для історії змін.

## English

Version 1.0.2 introduces a reference-matched industrial dashboard skin while preserving the integration behavior and editor controls.

Smart Heating is a local Home Assistant custom integration for hysteresis-based room heating control. It creates a climate entity, target-temperature and hysteresis number entities, optional switch entities, and an adaptive Lovelace card. The integration does not require a cloud account or external Python packages.

### Installation with HACS

Open HACS, choose **Custom repositories**, add `kdinya/ha-smart-heating`, select **Integration**, and install **Smart Heating**. Restart Home Assistant after installation. The repository publishes GitHub releases, so HACS can offer versioned upgrades.

### Manual installation

Copy the `custom_components/smart_heating` directory into your Home Assistant `config/custom_components/` directory. Restart Home Assistant. The integration serves its bundled card through the HACS-style `/hacsfiles/ha-smart-heating/smart-heating-card.js` Lovelace module automatically.

### Configuration

Go to **Settings → Devices & services → Add integration**, search for **Smart Heating**, and select a unique device name. The room-temperature sensor is required. Select `switch_1` if the integration should control a physical or helper switch automatically. `switch_2` is an optional independently exposed contact and is not changed by the hysteresis controller. Humidity, outdoor temperature, wind, and precipitation sensors are optional.

The integration creates a climate entity with `heat` and `off` modes, a target-temperature number from 5 to 35 °C, and a hysteresis number from 0.1 to 5 °C. The target and hysteresis can be changed from Home Assistant entities or from the card buttons. The climate entity restores its last enabled state, target temperature, and hysteresis after a Home Assistant restart.

### Hysteresis behavior

When enabled, heating turns on when the room temperature is less than or equal to `target - hysteresis`. It turns off when the room temperature reaches the target. While the temperature remains inside the hysteresis band, the previous heating state is retained. Turning the climate entity off always turns the controlled `switch_1` off.

### Lovelace card

Add the following card after the integration has created the climate entity:

```yaml
type: custom:smart-heating-card
entity: climate.your_smart_heating_entity
```

The card displays the current temperature, target temperature, humidity, weather values, connection scheme, boiler status, and control buttons. The `−` and `+` buttons request a 0.5 °C target-temperature change through the climate entity. The settings button opens the card popup; the visual editor is available from the Lovelace card editor.

The visual editor provides language selection, block position and scale controls, screen and panel proportions, panel height and spacing, line offset, effect enable/disable, flame opacity, flame position and flame scale. Visibility switches are placed immediately before the block they control: temperature integer, temperature decimal, temperature unit, humidity, outdoor temperature, wind, and precipitation. The heating effect is rendered as animated flame tongues rising behind the dial, so the digits remain readable.

### Updating and troubleshooting

After a HACS update, restart Home Assistant completely. The integration automatically finds old Smart Heating resources by filename, updates one to `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=<version>&build=<build>`, and removes duplicates. The `build` marker changes on every published refresh, which is what forces browsers to refetch the card. If the old card is still displayed, refresh the browser with `Ctrl+F5` or clear the browser cache.

The integration automatically finds old Smart Heating resources by filename, including `/hacsfiles/...`, `/api/...`, and old `/local/...` URLs, updates one to the canonical `/hacsfiles` URL, and deletes duplicates. If the climate entity is unavailable, check the configured room-temperature sensor and its state. If `switch_1` does not respond, verify that the selected entity is a switch and that Home Assistant can call its `turn_on` and `turn_off` services. The optional `switch_2` entity reflects the state of its configured switch and is not part of the automatic hysteresis output. Buttons on the relay itself take priority: contact 1 switched off on the device stays off (contact 1 is disabled), switched on it stays on until you use the contact 1 button or climate on/off on the card. On Home Assistant shutdown contact 1 is switched off before MQTT/Zigbee disconnect; contact 2 is kept as it is by default (configurable in the card editor).

**Power outage and inverter (optional).** In the card editor (Control → Power outage and inverter) choose the sensor with the time of the next outage (for example from the `ukraine_outages` integration), the sensor with the time the power comes back (shown on the card), how many minutes before the outage to turn the boiler off, how many minutes after the planned time to resume if the power did not go off, and an inverter template that is `true` while the house runs on the inverter, e.g. `{{ states('sensor.grid_voltage') | float(0) > 230 }}`. Before the outage and on the inverter contacts 1 and 2 are off and are not switched on automatically; you can still switch them on by hand from the card or the device. When the power is back the boiler follows its normal settings. Only the template decides whether the house runs on the inverter; without it the pause lasts from the minutes before the planned outage until the minutes after it. Above the room temperature the card shows when the power goes off and comes back (with the word "tomorrow" for tomorrow's times); with a template, a grid or inverter icon is shown to the right of the title. A template error keeps the previous state and is shown in the card. Service: `smart_heating.set_power_outage`; attribute `power_mode`: `normal`, `pre_outage`, `inverter`. Example for a smart plug that measures the voltage (above 230 V = inverter): `{% set v = states('sensor.zal_grid_monitor_voltage') %}{{ v | float > 230 if is_number(v) else 'unavailable' }}`.

### Development

The source card is `www/smart-heating-card.js`; the bundled runtime copy is `custom_components/smart_heating/www/smart-heating-card.js`. Keep them identical. Run the same checks CI runs before submitting changes:

```bash
python3 -m unittest discover -v
python3 -m compileall -q custom_components/smart_heating
node --check www/smart-heating-card.js
cmp www/smart-heating-card.js custom_components/smart_heating/www/smart-heating-card.js
npm install --no-save jsdom && node tests/card_smoke.mjs www/smart-heating-card.js
```

`tests/card_smoke.mjs` renders the card and its editor in a headless DOM and fails if any block the card positions has no matching editor control, or if a slider stops writing to the config. `SH_DEFAULTS` at the top of the card is the single source of truth for default values — add new settings there, not inline.

#### Publishing

HACS installs the repository from its latest GitHub **release**, that is from the commit the tag points at — not from the tip of `main`. Commits pushed to `main` alone are invisible to HACS. To publish the current code under the existing version, run:

```bash
GH_TOKEN=<token with repo scope> ./scripts/publish.sh
```

The script syncs both card copies, bumps `CARD_BUILD`, runs the tests, pushes `main`, force-moves the existing `vX.Y.Z` tag to the tip of `main` and refreshes the release. Afterwards, in Home Assistant: HACS → Smart Heating → ⋮ → **Redownload** → same version → restart Home Assistant → `Ctrl+F5`. Use a real version bump (new tag + new release) only when you want HACS to show an update notification.

## Українська — повна інструкція

### Встановлення через HACS

Відкрийте HACS, виберіть **Custom repositories**, додайте `kdinya/ha-smart-heating`, тип **Integration**, і встановіть **Smart Heating**. Після встановлення повністю перезапустіть Home Assistant. Версійні GitHub Releases використовуються HACS для оновлень.

### Ручне встановлення

Скопіюйте каталог `custom_components/smart_heating` до `config/custom_components/` Home Assistant і перезапустіть систему. Інтеграція автоматично подає картку через HACS-style endpoint і реєструє єдиний Lovelace-ресурс `/hacsfiles/ha-smart-heating/smart-heating-card.js`.

### Налаштування

Перейдіть до **Налаштування → Пристрої та сервіси → Додати інтеграцію**, знайдіть **Smart Heating** і задайте унікальну назву пристрою. Сенсор кімнатної температури є обов’язковим. `switch_1` — основний фізичний або допоміжний вимикач, яким керує гістерезіс. `switch_2` — необов’язковий незалежний контакт: інтеграція лише показує його фактичний стан і не вмикає його автоматично. Вологість, температура на вулиці, вітер та опади є необов’язковими сенсорами.

Інтеграція створює climate-сутність із режимами `heat` і `off`, числову сутність цільової температури в межах 5–35 °C та числову сутність гістерезісу в межах 0,1–5 °C. Після перезапуску Home Assistant відновлюються останній стан увімкнення, цільова температура та гістерезіс.

### Логіка гістерезісу

Коли керування увімкнене, котел вмикається при температурі кімнати, меншій або рівній `цільова температура − гістерезіс`. Вимикається він при досягненні цільової температури. Усередині смуги гістерезісу попередній стан зберігається. Перемикання climate у режим `off` завжди вимикає `switch_1`.

### Додавання картки

```yaml
type: custom:smart-heating-card
entity: climate.ваша_сутність_smart_heating
```

Картка показує поточну й цільову температуру, вологість, погоду, схему підключення, стан котла та кнопки керування. Кнопки `−` і `+` змінюють цільову температуру через climate із кроком 0,5 °C. Кнопка налаштувань відкриває попап, а візуальний редактор доступний у редакторі Lovelace.

У редакторі можна змінювати мову, положення й масштаб блоків, пропорції екрана та панелі, висоту й відстань між кнопками, положення лінії, увімкнення ефекту, прозорість, положення та масштаб полум’я. Перемикачі видимості розташовані безпосередньо перед блоками, якими керують: ціла й десяткова частини температури, одиниця температури, вологість, температура на вулиці, вітер та опади. Під час нагрівання язики полум’я виходять з-за верхньої частини кола, а цифри залишаються читабельними.

### Оновлення та усунення проблем

Після оновлення через HACS повністю перезапустіть Home Assistant. Інтеграція автоматично знаходить старі ресурси Smart Heating за назвою файлу, зокрема `/hacsfiles/...`, `/api/...` та старі `/local/...`, оновлює один до canonical URL `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=<версія>&build=<build>` і видаляє дублікати. Маркер `build` змінюється при кожній повторній публікації — саме він змушує браузер завантажити нову картку. Якщо відображається стара картка, виконайте `Ctrl+F5` або очистьте кеш браузера.

Якщо climate недоступний, перевірте сенсор кімнатної температури та його стан. Якщо `switch_1` не реагує, перевірте, що вибрана сутність є switch і Home Assistant має право викликати `turn_on` та `turn_off`. `switch_2` показує стан налаштованого вимикача і не є частиною автоматичного керування гістерезісом. Кнопки на самому реле мають пріоритет: контакт 1, вимкнений на пристрої, лишається вимкненим (контакт 1 вимикається, як кнопкою на картці); увімкнений на пристрої — лишається увімкненим, доки ви не натиснете кнопку контакту 1 або увімкнення/вимкнення клімату на картці. Під час вимкнення Home Assistant контакт 1 вимикається ще до відключення MQTT/Zigbee; контакт 2 за замовчуванням лишається як був (налаштовується в редакторі картки).

**Відключення світла та інвертор (необов’язково).** У редакторі картки (Керування → Відключення світла та інвертор) виберіть сенсор часу наступного відключення (наприклад, з інтеграції `ukraine_outages`), сенсор часу увімкнення світла (показується на картці), за скільки хвилин до відключення вимкнути котел, через скільки хвилин після запланованого часу ввімкнути, якщо світло не вимкнули, і шаблон, що дає `true`, коли будинок живиться від інвертора, наприклад `{{ states('sensor.grid_voltage') | float(0) > 230 }}`. Перед відключенням і на інверторі контакти 1 і 2 вимкнені й автоматично не вмикаються; вручну з картки або пристрою — можна. Коли світло повернулось, котел працює за своїми налаштуваннями. Лише шаблон визначає, чи будинок живиться від інвертора; без шаблону пауза триває від хвилин до запланованого відключення до хвилин після нього. Над поточною температурою картка дрібно показує, коли світло вимкнуть і коли увімкнуть (зі словом «завтра» для завтрашнього часу); якщо шаблон задано, праворуч від заголовка видно значок мережі або інвертора. Помилка шаблону — лишається попередній стан, помилку видно в картці. Сервіс: `smart_heating.set_power_outage`; атрибут `power_mode`: `normal`, `pre_outage`, `inverter`. Приклад для розумної розетки, що міряє напругу (понад 230 В — інвертор): `{% set v = states('sensor.zal_grid_monitor_voltage') %}{{ v | float > 230 if is_number(v) else 'unavailable' }}`.

> Для YAML-режиму Lovelace Home Assistant не має writable resource store для інтеграцій. У такому випадку вручну видаліть старий запис `/local/smart-heating-card.js` з `resources:` у YAML-дашборді та додайте `/hacsfiles/ha-smart-heating/smart-heating-card.js`.
