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
- **JavaScript-картка подається самою інтеграцією за адресою `/hacsfiles/ha-smart-heating/smart-heating-card.js` і сама додається в ресурси Lovelace** (нічого не копіюється в `/config/www`).

## HACS

[![Додати до HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kdinya&repository=ha-smart-heating&category=integration)

У HACS відкрийте **Custom repositories**, додайте `kdinya/ha-smart-heating` як **Integration**, встановіть інтеграцію та перезапустіть Home Assistant. Для оновлення через HACS використовуйте релізи GitHub і після оновлення виконайте повний перезапуск Home Assistant.

## Встановлення інтеграції

Для HACS додайте цей репозиторій як custom repository типу **Integration**, встановіть **Smart Heating** і перезапустіть Home Assistant. Для ручного встановлення скопіюйте `custom_components/smart_heating` у каталог `config/custom_components/`.

Під час запуску інтеграція автоматично:

1. подає `www/smart-heating-card.js` за адресою `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=<версія>&build=<build>` (зараз `v=1.1.0`, `build` змінюється при кожній публікації);
2. завантажує картку в браузер ще до малювання дашборду (`add_extra_js_url`);
3. у дашбордах у режимі **storage** (звичайний, з UI) створює один ресурс типу `JavaScript module` — маленький завантажувач (`data:text/javascript,...`), який підтягує файл картки з адреси вище й повторює спробу, поки Home Assistant ще стартує.

Картка не копіюється в `/config/www` і не реєструється через `/local`. Додавати ресурс вручну не потрібно. Після оновлення через HACS виконайте **повний перезапуск Home Assistant**, а потім оновіть браузер через `Ctrl+F5`.

Старі ресурси Smart Heating (`/local/...`, `/api/...`, `/hacsfiles/...`, дублікати) інтеграція знаходить за назвою файлу `smart-heating-card.js`, лишає один і видаляє решту.

**Дашборд у режимі YAML.** Тут Home Assistant не дає інтеграціям змінювати ресурси, тому приберіть старі записи `/local/smart-heating-card.js` і дублікати з `resources:` вручну та додайте один:

```yaml
lovelace:
  resources:
    - url: /hacsfiles/ha-smart-heating/smart-heating-card.js
      type: module
```

## Видалення

Спочатку видаліть запис **Smart Heating** у `Налаштування → Пристрої та сервіси`, дочекайтеся завершення видалення та перезапустіть Home Assistant. Інтеграція видалить єдиний Lovelace-ресурс, якщо це був останній запис Smart Heating. Лише після цього видаляйте репозиторій через HACS. Якщо спочатку видалити файли інтеграції через HACS, автоматичне очищення не запуститься; у такому разі ресурс `/hacsfiles/ha-smart-heating/smart-heating-card.js` потрібно видалити вручну в `Налаштування → Панелі керування → Ресурси`.

## Картка

```yaml
type: custom:smart-heating-card
entity: climate.gazovyi_kotel
```

Поле `entity` — сутність клімату, створена інтеграцією. Кнопки змінюють цільову температуру з кроком 0,5 °C.

З версії 1.1.0 картка має новий дизайн, розроблений і перевірений у [ha-smart-heating-card-beta](https://github.com/kdinya/ha-smart-heating-card-beta). Картки з `type: custom:smart-heating-card-beta` продовжують працювати і без beta-репозиторію, але краще змінити тип на `custom:smart-heating-card` і видалити beta з HACS та ресурсів Lovelace.

## Логіка гістерезісу

Котел вмикається, коли кімнатна температура нижча або дорівнює `цільова температура − гістерезіс`, і вимикається, коли досягає цільової температури. Значення цілі: 5–35 °C, гістерезісу: 0,1–5 °C.

## Ліцензія

MIT. Поточна версія: **1.1.0**. Дивіться [CHANGELOG.md](CHANGELOG.md) для історії змін.

## English

Current version: **1.1.0**.

Smart Heating is a local Home Assistant custom integration for hysteresis-based room heating control. It creates a climate entity, target-temperature and hysteresis number entities, optional switch entities, and an adaptive Lovelace card. The integration does not require a cloud account or external Python packages.

### Installation with HACS

Open HACS, choose **Custom repositories**, add `kdinya/ha-smart-heating`, select **Integration**, and install **Smart Heating**. Restart Home Assistant after installation. The repository publishes GitHub releases, so HACS can offer versioned upgrades.

### Manual installation

Copy the `custom_components/smart_heating` directory into your Home Assistant `config/custom_components/` directory. Restart Home Assistant. The integration serves its bundled card at `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=<version>&build=<build>`, preloads it before dashboards are drawn, and in storage-mode dashboards adds one small loader resource (`data:text/javascript,...`) that fetches the card and retries while Home Assistant is still starting. Nothing is copied to `/config/www`. For YAML-mode dashboards add `/hacsfiles/ha-smart-heating/smart-heating-card.js` (type `module`) to `resources:` yourself and remove old `/local/smart-heating-card.js` entries and duplicates.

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

Since 1.1.0 the card uses the redesign developed in [ha-smart-heating-card-beta](https://github.com/kdinya/ha-smart-heating-card-beta). Cards with `type: custom:smart-heating-card-beta` keep working without the beta repository; change the type to `custom:smart-heating-card` and remove the beta from HACS and the Lovelace resources.

The card displays the current temperature, target temperature, humidity, weather values, connection scheme, boiler status, and control buttons. The `−` and `+` buttons request a 0.5 °C target-temperature change through the climate entity. The settings button opens the card popup; the visual editor is available from the Lovelace card editor.

The visual editor provides language selection, block position and scale controls, screen and panel proportions, panel height and spacing, line offset, effect enable/disable, flame opacity, flame position and flame scale. Visibility switches are placed immediately before the block they control: temperature integer, temperature decimal, temperature unit, humidity, outdoor temperature, wind, and precipitation. The heating effect is rendered as animated flame tongues rising behind the dial, so the digits remain readable.

### Updating and troubleshooting

After a HACS update, restart Home Assistant completely. The integration automatically finds old Smart Heating resources by filename, updates one to `/hacsfiles/ha-smart-heating/smart-heating-card.js?v=<version>&build=<build>`, and removes duplicates. The `build` marker changes on every published refresh, which is what forces browsers to refetch the card. If the old card is still displayed, refresh the browser with `Ctrl+F5` or clear the browser cache.

All settings are stored in Home Assistant, not in the browser: programs, hysteresis, Eco, limits, outage rules and the card theme, theme schedule, language and labels. Clearing the browser cache, a HACS update or redownload, or opening the dashboard on another device does not reset them. If the integration entry is deleted and added again with the same name, its settings are restored.

If the climate entity is unavailable, check the configured room-temperature sensor and its state. If `switch_1` does not respond, verify that the selected entity is a switch and that Home Assistant can call its `turn_on` and `turn_off` services. The optional `switch_2` entity reflects the state of its configured switch and is not part of the automatic hysteresis output. Buttons on the relay itself take priority: contact 1 switched off on the device stays off (contact 1 is disabled), switched on it stays on until you use the contact 1 button or climate on/off on the card. On Home Assistant shutdown contact 1 is switched off before MQTT/Zigbee disconnect; contact 2 is kept as it is by default (configurable in the card editor).

**Room temperature after a restart.** After a Home Assistant start, or when the room sensor comes back from `unavailable`, a battery Zigbee sensor may show an old cached value until it reports again. Until the sensor sends a new reading (at most 15 minutes) the card shows the room temperature dimmed, with a tooltip that it may be old (attribute `room_temperature_fresh`). Heating control keeps using the value.

**Power outage and inverter (optional).** In the card editor (Control → Power outage and inverter) choose the sensor with the time of the next outage (for example from the `ukraine_outages` integration), the sensor with the time the power comes back (shown on the card), how many minutes before the outage to turn the boiler off, how many minutes after the planned time to resume if the power did not go off, and an inverter template that is `true` while the house runs on the inverter, e.g. `{{ states('sensor.grid_voltage') | float(0) > 230 }}`. Before the outage and on the inverter contacts 1 and 2 are off and are not switched on automatically; you can still switch them on by hand from the card or the device. When the power is back the boiler follows its normal settings. Only the template decides whether the house runs on the inverter; without it the pause lasts from the minutes before the planned outage until the minutes after it. Above the room temperature the card shows when the power goes off and comes back (with the word "tomorrow" for tomorrow's times); with a template, a grid or inverter icon is shown to the right of the title. A template error keeps the previous state and is shown in the card. After a Home Assistant start, a template change or a sensor of the template coming back from `unavailable`, the boiler waits for fresh data: an old cached value is not trusted, and the boiler stays paused as on the inverter (attribute `power_wait_data`). A sensor that comes back with another value than it had before it went away counts as fresh at once. If the template uses the `stale` variable (the list of sensors whose value may still be the old one), one sensor with a new value is enough and the template skips the stale ones; without it, every available sensor of the template must show a new value. The wait lasts at most 15 minutes: a plug that reports only on change can keep a steady voltage for a long time, so after that the current values are trusted. The last values of the sensors are kept across restarts: a sensor that shows another value after a restart counts as fresh at once. Example for several plugs: the plug that changed last and is not stale decides, above 230.5 V = inverter, 0 V = no data:

```jinja
{% set sockets = ['sensor.plug_1_voltage', 'sensor.plug_2_voltage'] %}
{% set skip = stale if stale is defined else [] %}
{% set ns = namespace(t=none, v=none) %}
{% for e in sockets if e not in skip %}
  {% set s = states(e) %}
  {% if is_number(s) and s | float > 100 %}
    {% set t = states[e].last_changed %}
    {% if ns.t is none or t > ns.t %}{% set ns.t = t %}{% set ns.v = s | float %}{% endif %}
  {% endif %}
{% endfor %}
{{ 'unavailable' if ns.v is none else ns.v > 230.5 }}
```

 Tip: treat 0 V (the plug restarts while switching) as no data, e.g. `is_number(v) and v | float > 100`. Service: `smart_heating.set_power_outage`; attribute `power_mode`: `normal`, `pre_outage`, `inverter`. Example for a smart plug that measures the voltage (above 230 V = inverter): `{% set v = states('sensor.zal_grid_monitor_voltage') %}{{ v | float > 230 if is_number(v) else 'unavailable' }}`.

The schedule part can be switched off with **Control the boiler by the outage schedule**: then the outage sensor is ignored (no pause before the outage, no pre-heat), while the inverter template keeps working. **Pre-heat before the outage** (off by default, needs the schedule switch on): at the chosen number of minutes before the outage (it must be earlier than the turn-off time) the card checks the room once; if it is at least the chosen delta (from 0.1 °C) below the target, the boiler is turned on and runs until the turn-off hysteresis is reached or the scheduled turn-off comes. Example: outage at 22:00, turn off 10 minutes before, pre-heat 20 minutes before with delta 0.1 → at 21:40 the boiler turns on if the room is 0.1 °C or more below the target, and at 21:50 it is turned off. Attributes: `outage_control_enabled`, `preheat_enabled`, `preheat_lead_min`, `preheat_delta`, `power_preheat_at`; `power_mode` is `preheat` during the window. **When to start pre-heat** picks the rule for that check: *Target − value* (room at least the value below the target, default), *Target + turn-off delta* (room below the normal turn-off point), *Target + value* (room not above target + the value; it then heats at least up to that point).

The same schedule and pre-heat settings open from the centre (flame) button of the card's bottom panel; the button is highlighted while the schedule control is on. With an outage sensor selected, two icons in the bottom-left corner of the screen show the state: schedule control (green on, red while the boiler is off before the outage, grey off) and pre-heat (orange on, pulsing during the pre-heat window, grey off).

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

Усі налаштування зберігаються в Home Assistant, а не в браузері: програми, гістерезис, Еко, межі температур, правила відключень, а також тема картки, розклад теми, мова і підписи. Очищення кешу браузера, оновлення чи повторне завантаження через HACS або відкриття дашборду на іншому пристрої їх не скидають. Якщо видалити інтеграцію й додати знову з тією самою назвою, налаштування відновляться.

Якщо climate недоступний, перевірте сенсор кімнатної температури та його стан. Якщо `switch_1` не реагує, перевірте, що вибрана сутність є switch і Home Assistant має право викликати `turn_on` та `turn_off`. `switch_2` показує стан налаштованого вимикача і не є частиною автоматичного керування гістерезісом. Кнопки на самому реле мають пріоритет: контакт 1, вимкнений на пристрої, лишається вимкненим (контакт 1 вимикається, як кнопкою на картці); увімкнений на пристрої — лишається увімкненим, доки ви не натиснете кнопку контакту 1 або увімкнення/вимкнення клімату на картці. Під час вимкнення Home Assistant контакт 1 вимикається ще до відключення MQTT/Zigbee; контакт 2 за замовчуванням лишається як був (налаштовується в редакторі картки).

**Поточна температура після перезапуску.** Після запуску HA або повернення кімнатного сенсора з `unavailable` батарейний Zigbee-сенсор може показувати старе збережене значення, поки не надішле нове. Доки сенсор не надішле нове значення (не довше 15 хвилин), картка показує поточну температуру приглушено, з підказкою, що вона може бути старою (атрибут `room_temperature_fresh`). Керування котлом і далі використовує це значення.

**Відключення світла та інвертор (необов’язково).** У редакторі картки (Керування → Відключення світла та інвертор) виберіть сенсор часу наступного відключення (наприклад, з інтеграції `ukraine_outages`), сенсор часу увімкнення світла (показується на картці), за скільки хвилин до відключення вимкнути котел, через скільки хвилин після запланованого часу ввімкнути, якщо світло не вимкнули, і шаблон, що дає `true`, коли будинок живиться від інвертора, наприклад `{{ states('sensor.grid_voltage') | float(0) > 230 }}`. Перед відключенням і на інверторі контакти 1 і 2 вимкнені й автоматично не вмикаються; вручну з картки або пристрою — можна. Коли світло повернулось, котел працює за своїми налаштуваннями. Лише шаблон визначає, чи будинок живиться від інвертора; без шаблону пауза триває від хвилин до запланованого відключення до хвилин після нього. Над поточною температурою картка дрібно показує, коли світло вимкнуть і коли увімкнуть (зі словом «завтра» для завтрашнього часу); якщо шаблон задано, праворуч від заголовка видно значок мережі або інвертора. Помилка шаблону — лишається попередній стан, помилку видно в картці. Після запуску HA, зміни шаблону або повернення сенсора шаблону з `unavailable` котел чекає свіжих даних: старе збережене значення не враховується, котел на паузі, як на інверторі (атрибут `power_wait_data`). Сенсор, що повернувся з іншим значенням, ніж мав перед зникненням, одразу вважається свіжим. Якщо шаблон використовує змінну `stale` (список сенсорів, у яких може бути ще старе значення), досить одного сенсора з новим значенням, а застарілі шаблон пропускає; без неї нове значення має показати кожен доступний сенсор шаблону. Очікування триває не довше 15 хвилин: розетка, що надсилає дані лише при зміні, може довго тримати ту саму напругу, тож після цього поточні значення вважаються правильними. Останні значення сенсорів зберігаються між перезапусками: сенсор, що після перезапуску показує інше значення, одразу вважається свіжим. Приклад для кількох розеток: вирішує розетка, що змінилася останньою і не застаріла, понад 230,5 В — інвертор, 0 В — немає даних:

```jinja
{% set sockets = ['sensor.plug_1_voltage', 'sensor.plug_2_voltage'] %}
{% set skip = stale if stale is defined else [] %}
{% set ns = namespace(t=none, v=none) %}
{% for e in sockets if e not in skip %}
  {% set s = states(e) %}
  {% if is_number(s) and s | float > 100 %}
    {% set t = states[e].last_changed %}
    {% if ns.t is none or t > ns.t %}{% set ns.t = t %}{% set ns.v = s | float %}{% endif %}
  {% endif %}
{% endfor %}
{{ 'unavailable' if ns.v is none else ns.v > 230.5 }}
```

 Порада: 0 В (розетка перезавантажується під час перемикання) вважайте відсутністю даних, наприклад `is_number(v) and v | float > 100`. Сервіс: `smart_heating.set_power_outage`; атрибут `power_mode`: `normal`, `pre_outage`, `inverter`. Приклад для розумної розетки, що міряє напругу (понад 230 В — інвертор): `{% set v = states('sensor.zal_grid_monitor_voltage') %}{{ v | float > 230 if is_number(v) else 'unavailable' }}`.

Керування за графіком можна вимкнути перемикачем **Керувати котлом за графіком відключень**: тоді сенсор відключень не враховується (ні паузи перед відключенням, ні прогріву), а шаблон інвертора працює як і раніше. **Прогрів перед відключенням** (за замовчуванням вимкнений, доступний лише з увімкненим керуванням за графіком): за вибрану кількість хвилин до відключення (раніше, ніж час вимкнення котла) картка один раз перевіряє кімнату; якщо температура нижча за цільову щонайменше на вибрану дельту (від 0,1 °C), котел вмикається і працює, доки не спрацює гістерезис вимкнення або не настане час вимкнення за графіком. Приклад: відключення о 22:00, вимкнення за 10 хв, прогрів за 20 хв з дельтою 0,1 → о 21:40 котел вмикається, якщо в кімнаті на 0,1 °C або більше холодніше за цільову, а о 21:50 вимикається. Атрибути: `outage_control_enabled`, `preheat_enabled`, `preheat_lead_min`, `preheat_delta`, `power_preheat_at`; у вікні прогріву `power_mode` = `preheat`. **Коли вмикати прогрів** задає правило цієї перевірки: *Цільова − значення* (у кімнаті щонайменше на значення нижче цільової, за замовчуванням), *Цільова + дельта вимкнення* (нижче звичайної точки вимкнення котла), *Цільова + значення* (не вище цільової + значення; тоді гріє щонайменше до цієї точки).

Ці самі налаштування графіка і прогріву відкриваються центральною кнопкою (полум'я) нижньої панелі картки; кнопка підсвічена, поки керування за графіком увімкнене. Коли вибрано сенсор відключень, дві іконки в лівому нижньому куті екрана показують стан: керування за графіком (зелена — увімкнено, червона — котел вимкнено перед відключенням, сіра — вимкнено) і прогрів (помаранчева — увімкнено, пульсує у вікні прогріву, сіра — вимкнено).
