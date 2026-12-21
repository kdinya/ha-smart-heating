# Changelog

## 1.1.1 — 2026-12-16

- Card: the statistics window no longer shows **undefined** instead of its title, the chart caption, the room temperature legend, the Contact 1 runtime and cycles labels and the note at the bottom — they now use translated texts (uk/en). The **◀ Yesterday** button no longer shows the arrow twice.
- Card: the statistics window has a table of when Contact 1 was closed and opened that day (start, end, duration, total), with a row between periods showing how long the boiler was off — the times the boiler was allowed to run. The contact is the one chosen as Contact 1 in the settings (`switch_1`), not a fixed entity; its name is shown above the table. A period still running shows **now**, a period cut by a lost relay shows **no connection**. New test `tests/card_c1_log.mjs`.
- Card: the statistics chart can be zoomed to see when the room temperature turned (boiler on/off) to the minute — +/− buttons, the mouse wheel or two fingers zoom (down to 15 min), dragging left/right moves along the day, ⤢ shows the whole day again. The time grid gets finer when zoomed (6 h → 5 min) and the temperature scale follows the visible part. Only the chart is redrawn, the window is not rebuilt. A new day opens unzoomed. New test `tests/card_stats_zoom.mjs`.
- Fix: the hysteresis turn-on and turn-off points are rounded to 0.01 before they are compared with the room temperature. Floating-point maths made some of them a hair off (e.g. target 22.2 − 0.1 = 22.0999…, so a room at exactly 22.10 did not switch the boiler on). Behaviour is otherwise unchanged.
- Card: Eco mark placement — the Eco temperature now starts at the top of the whole-number digits and the **ECO** word at the top of the decimal digit (both still end at the right edge of °C and follow the decimal/°C size settings).
- Card: setting the target to the Eco temperature with −/+ now shows the full Eco look at once (green scale, −/+ rings, Eco mark, green **ECO** badge on the schedule button); the Eco on/off button still shows the real Eco timer.
- Card: on phones the fifth left block keeps its icons in one row inside the block — gaps and icons shrink to fit instead of running into the right edge.
- Card: Eco is easy to see. While Eco is on (quick Eco timer or an Eco hour of the active program): the spinning scale inside the dial (animated dial effects) is green, the −/+ rings are green (also when the target equals the Eco temperature), the Eco badge of the schedule button is green, and the Eco temperature with the word **ECO** sits next to the room temperature — above the decimal digits and °C, right-aligned with °C and scaled with the decimal/°C size — instead of the hard-to-read pill above the dial (the pill is still shown for a program outside its Eco hours).
- Card: Eco on/off button in the fifth left block, to the right of the theme button. On starts the quick Eco timer for 24 h (the longest the service allows), off cancels it. New test `tests/card_eco.mjs`.
- Card: the current and target temperature digits look as before 1.1.0 again — thinner 7-segment strokes (as in beta 0.10.2), the decimal part of the room temperature is back to 0.8 of the digit size. A size you set yourself in the editor is kept.
- Card: the **Turn-off hysteresis** slider and −/+ start at 0.1 °C, the smallest value the integration accepts (it used to go down to 0 and then jump back).
- Editor: **Card proportion (W/H)** moves in 0.01 steps, so its reset button brings back the default 1.64 exactly.
- Card: smoother on tablets — the blurred background is drawn once instead of on every animation frame, and each flame tongue is one ready picture instead of a masked, blended gradient box (about 3× fewer GPU passes per frame). The look stays the same.
- Card: opening and closing a window (menu, program, statistics, outages) no longer makes the tablet redraw the whole card underneath (about 0.5 s of GPU work before; now almost none). The card under a window is still hidden from screen readers and Tab stays inside the window.
- Card: a −/+ tap and the clock re-check only their own part of the card on the next update instead of the whole card (~424 → ~78 nodes); the clock text is written only when it really changes.
- Card: a card that is not on the page (another dashboard view) does no work on state updates and redraws once when it is shown again.
- Card: no more lag on tablets once the sensors are online — every new temperature, humidity, wind or clock value made the browser re-draw the heavy layer under it (dial ring, glows, shadows): ~0.5 s of drawing per update in a tablet-like test, ~0.14 s per −/+ tap. The changing texts are now drawn on their own layers: ~2 s → ~0.01 s for three updates, ~0.4 s → ~0.005 s for three taps. The look stays the same.
- Card: the block shapes are no longer re-measured (a forced page layout) on every Home Assistant update, only when the card size, layout or settings change; the clock, date and outage times reuse one date formatter instead of making a new one each time.
- Inverter template: the boiler waits for fresh data. After a Home Assistant start, a template change or a source sensor coming back from `unavailable`/`unknown`, the sensors in the template may show an old cached value (MQTT retained state, restored state). Until every available sensor of the template shows a new value, "grid" is not trusted: the pause stays on as on the inverter (contacts 1 and 2 off, by hand still possible). "Inverter" from any value is accepted at once. New attribute `power_wait_data` (not recorded); the card tooltip of the power icon says "Waiting for fresh power data". Saving other outage settings no longer restarts the check. Found in the live HA on 2026-12-17: HA restarted at 22:29 while on the inverter, the plugs showed 228.8 V / 218 V until 23:28 and the template said "grid".
- Inverter template: one plug with a new value is enough. A sensor that comes back from `unavailable` with another value than it had before counts as fresh at once (only the same value is suspect). The template gets the variable `stale` — the sensors whose value may still be a cached one; a template that uses it skips them, and the wait ends with the first fresh sensor. Templates without `stale` still wait for every sensor. While waiting, "no trusted data yet" is no longer shown as a template error. Found in the live HA on 2026-12-18: the grid came back at 00:10, plug T34 showed 222.3 V at once, plug No1 kept its cached 234 V until 00:22 and the boiler waited 12 minutes.
- Inverter template: the wait for fresh data lasts at most 15 minutes, then the current values are trusted (warning in the log). The last values of the template sensors are kept across restarts, so a sensor showing another value after a restart is fresh at once. Found in the live HA on 2026-12-18: after a restart at 08:08 both plugs kept a steady 220 V (Zigbee reports only on change) and the boiler stayed paused with the grid on.
- Room temperature: after a Home Assistant start (or the room sensor coming back from `unavailable`) the value is marked as not yet confirmed until the sensor sends a new reading, at most 15 minutes. New attribute `room_temperature_fresh` (not recorded); the card dims the room temperature and its tooltip says it may be old. Heating control keeps using the value as before. Found in the live HA on 2026-12-18: after the restart at 08:08 the hall sensor showed a cached 22.54 °C for several minutes before its first real reading of 21.26 °C.
- Contact 2: a late echo of the integration's own command (within 3 s) is no longer taken for a press on the device, so a short pause cannot clear the contact 2 setting.
- Card: the centre dial no longer goes missing. When the program or ECO pill appeared while the dial itself had not changed, the card put an empty placeholder in place of the dial (both layouts); now any such placeholder left behind triggers a full patch. New test `tests/card_dial_parts.mjs`.
- Card: the room temperature integer, decimal digits and °C sit on one bottom line again at any decimal/°C size — the row is aligned by the digits' baseline instead of the boxes' bottom (the smaller decimal and the °C were drawn lower).
- Tests: every editor slider (111) is checked: the value is saved, the editor reopens with it, the card changes, reset and −/+ work.

## 1.1.0 — 2026-12-16

The new card design from the beta (`ha-smart-heating-card-beta` 0.11.1) is now the card of the integration. The Home Assistant storage keeps its format (one new key, older versions ignore it); card settings in the dashboard keep working.

- Card: new look — photo backgrounds per theme (dark / light) and layout (wide / phone), glass blocks and panel with a soft gradient, a reworked central dial and bottom panel, theme switching (with a schedule), layouts for 16:9, 4:3, portrait tablets and phones, sentence-case block titles, keyboard focus ring, all pop-up windows modal.
- Card: a reduced block-based visual editor (left/right blocks, panel, dial, opacity of blocks and panel, background blur/dim, custom background image).
- Card: −/+ and settings sliders show the new value at once and send it to Home Assistant once, after a short pause (`send_delay`, 0–5000 ms, default 800; 0 = at once); a pending value is sent when the tab is hidden or the card is removed. Only the parts of the card that changed are redrawn; no long colour transitions when the theme changes; the animated flame no longer uses blur.
- Card: the pre-heat start rule (Target − value / Target + turn-off delta / Target + value) is in the editor and in the outage window, as in 1.0.9.
- Migration: browser settings saved by the beta card (language, theme, temperature step, programs, Eco timer, ...) are taken over once. Dashboards with `type: custom:smart-heating-card-beta` keep working (the integration registers that name too); you can change the type to `custom:smart-heating-card` and remove the beta from HACS and from the Lovelace resources.
- Settings are kept in Home Assistant: the card theme, the theme schedule, the language and the custom labels (with their visibility) are saved by the integration (new service `smart_heating.set_card_settings`, attribute `card_settings`, not written to the recorder). They no longer reset after a browser cache clean and are the same on every device and browser; a change on one device shows on the others. The browser copy is only a mirror: on the first start the settings this browser saved before are moved to Home Assistant once, if Home Assistant has none yet. With an older integration the card keeps using the browser storage.
- The +/− target step follows the value saved in Home Assistant; an old value left in one browser no longer overrides it.
- Remove and re-add: when the integration entry is deleted, its settings (programs, hysteresis, Eco, limits, outage rules, card settings) are kept as a backup and restored when an entry with the same name is added again. A HACS redownload or update never touches them.
- Tests: the card tests of the beta (`card_smoke`, `card_interactions`, `controls_regression`, `perf_debounce`) run in CI; the repository contract follows the new editor. New Home Assistant test `tests/ha_integration/ha_preheat_mode.py`: the pre-heat rule is saved, survives a restart and each rule turns the boiler on at the right temperature.

## 1.0.9 — 2026-12-14

- New: **When to start pre-heat** — three rules for the pre-heat check before the outage (card editor and the outage window): **Target − value** (on if the room is at least the value below the target; the old rule and the default, saved settings keep working), **Target + turn-off delta** (on if the room is below target + the turn-off hysteresis, i.e. anything short of the normal turn-off point; no value needed), **Target + value** (on if the room is not above target + the value; the boiler then heats at least up to target + the value). Service `set_power_outage`: `preheat_mode` = `below` / `off_delta` / `above`.
- Card: the blue flame in the temperature dial is redrawn as a crown of nine flame tongues standing on the dial's arc — the middle one is the tallest, the outer ones lower, each with a pointed tip and a white core and flickering on its own. It shows only while contact 1 is closed; while it burns, the warm background glow inside the dial is hidden so the blue stays clean. With contact 1 open the dial background is calm grey (no blue glow or sparks).
- Card: the grid and inverter icons next to the title are larger and drawn as a power pylon and an inverter (display with a sine wave, vents, a blinking LED).
- Card: the "power goes off / comes back" line is anchored to the temperature dial instead of the room temperature: it sits inside the top of the dial and its size follows the dial, so it no longer spreads over the dial on tablets. First row: a bulb icon and a short word ("Goes off" / "Back on"), second row: the time in a coloured pill (amber before an outage, green before power comes back); the full text is in the tooltip.
- Card: animated background in the temperature dial — a slowly turning glow, a tick ring with a sweeping light and rising sparks. Warm colours while heating or pre-heating, cool while idle, calm grey when heating is off. Pauses off-screen and with reduced motion. Switch: card editor → **Animated temperature dial background** (`dial_fx: false`).
- New: the centre button of the bottom panel (flame) is now active. It opens a window with the outage schedule and pre-heat settings (the same as in the card editor: schedule switch, minutes before the outage to turn off, minutes to resume, pre-heat switch, check time and delta), so they can be changed without opening the editor. The button is highlighted while the schedule control is on. The window changes only these settings; sensors and the inverter template stay in the editor.
- New: two small status icons in the bottom-left corner of the card screen (only when an outage sensor is selected): outage schedule control (green — on, red — boiler turned off before the outage, grey and crossed out — off) and pre-heat (orange — on, pulsing while the pre-heat window is running, grey — off). The tooltip names the state and the check time.
- Card editor: in the outage section the captions of the schedule and pre-heat fields and switches are now under their field or switch.
- Card (optimization 3.1.1): the screen buttons, bottom panel, contact cards, program/ECO, statistics and outage windows use one shared click handler that reads the current state on every click, instead of re-attaching listeners on every redraw. No visible change.
- Tests (optimization 3.1.0): `tests/card_interactions.mjs` clicks every card button and slider and checks the exact Home Assistant service call, also after a state update; run from the card smoke test.
- Fix: `scripts/publish.sh` runs the unit tests with `unittest` (as CI does); `pytest tests/` stopped at collecting `tests/ha_integration`.

- New (optimization stage 5): power outage schedule and inverter. Optional settings in the card editor (Control → Power outage and inverter), stored in the integration: next-outage timestamp sensor, power-back timestamp sensor (shown on the card), minutes before the outage to turn the boiler off, minutes after the planned time to resume if the power did not go off, and an inverter template (`true` = on inverter). Contacts 1 and 2 are turned off before a scheduled outage and while the house runs on the inverter; switching them on by hand from the card or the device is still possible and survives a restart. When the power is back the boiler follows its own settings again. An inverter template error or `unavailable` keeps the previous state, is logged and shown in the card. Only the template decides whether the house really runs on the inverter (the schedule may say "outage" while the grid is still there); without a template the pause lasts from the minutes before the planned outage until the minutes after it. The card shows one small line above the room temperature with whichever event comes first: "Power goes off at 20:00" or "Power comes back at 06:00" (the word "tomorrow" when the time is tomorrow) and, with a template, a grid or inverter icon to the right of the title. New service `smart_heating.set_power_outage`, new attributes `power_mode` (`normal`/`pre_outage`/`inverter`), `power_resume_at`, `power_outage_at`, `power_next_outage`, `power_back_at`, `contact_1_effective`, `contact_2_effective`. Without settings nothing changes.

- Performance (optimization stage 1, see `OPTIMIZATION.md`): humidity, outdoor temperature and wind are rounded in the climate attributes exactly as the card displays them, so sensor drift of 0.01 no longer creates new states and recorder rows. Removed duplicate or unused climate attributes (`room_temperature`, `target_temperature`, `hysteresis`, `enabled`, `eco_timer_remaining`, `weather`, `contact_2_state`, `switch_2_state`, untranslated `contact_N_alert`; use `current_temperature`, `temperature`, `hysteresis_on`, the hvac mode, `eco_timer_until`, `weather_condition` and `contact_N_alert_code` instead). Configuration-like attributes are excluded from the recorder. Number and switch entities write their state only when their own value changes, and duplicate state writes after setters were removed. Heating logic and the card are unchanged.
- Reliability (optimization stage 2): after a Home Assistant restart no relay is switched until the climate entity has restored its previous heat/off mode (previously the boiler could be switched on for a moment while heating was off). The hourly schedule and the end of an Eco timer now take effect on time instead of at the next sensor update, and a relay that does not follow a command is flagged after `relay_timeout` even without new events. Weather attribute-only updates (same condition, new temperature/wind) are no longer ignored. A change of contact 2 no longer re-runs the hysteresis. Outputs use the services of their own domain (`input_boolean`, `light`, ...). Hysteresis on/off, Eco temperature, relay check time and temperature step are also kept in storage. The climate entity uses the `native_*` temperature properties on Home Assistant 2026.12+ (the old names stop working in 2027.11) and keeps the old names on older versions. Timers are cancelled on unload and shutdown.
- Fix: the device's own buttons now win over the card. The contact 1 button on the relay works like the card's contact 1 button: switched off on the relay, contact 1 is disabled and stays off instead of being switched straight back on; switched on, contact 1 (and the climate, if it was off) is enabled and from then on the thermostat drives it by the room temperature. The card shows the new state.
- Fix: on slow devices (a wall tablet, a kiosk app) the card showed "Custom element doesn't exist" and appeared only after a while, because the dashboard was drawn before the card file had loaded. The integration now also registers the card with the frontend at boot (`add_extra_js_url`), with the same URL as the Lovelace resource, so the browser loads it once and before any dashboard. Takes effect after a Home Assistant restart.
- Fix: on a kiosk the card could show "Configuration error" for a while right after Home Assistant started, because the card file still returned 404 while the integration was loading and the frontend did not try again. The Lovelace resource is now a tiny loader that retries the card file every second (up to a minute) until it is available.
- New: the power outage section of the card editor has a switch **Control the boiler by the outage schedule** (on by default, as before). Switched off, the outage sensor is ignored — no pause before the outage and no pre-heat; the inverter template keeps working.
- New: **Pre-heat before the outage** (off by default, only with the schedule switch on). At the chosen number of minutes before the outage (must be earlier than the turn-off time) the room is checked once; if it is at least the chosen delta (0.1–5 °C) below the target, the boiler is turned on and runs until the turn-off hysteresis or the scheduled turn-off. New service fields `outage_control_enabled`, `preheat_enabled`, `preheat_lead_min`, `preheat_delta`; new attributes of the same names and `power_preheat_at`; `power_mode` is `preheat` during the window.
- Card (optimization stage 3, continued): a burst of state updates is drawn once per frame; relay and sensor updates that change nothing visible (for example only `linkquality`) no longer redraw the card; when the markup did not change the DOM is left alone, and the base stylesheet is not re-parsed when only the content changed; animations pause while the card is off-screen or the tab is hidden; rendering no longer writes to `localStorage`; the relay history for statistics is requested without attributes, and today's statistics are refreshed at most once a minute. The look of the card is unchanged.
- Docs: README and `info.md` describe one card resource scheme (`/hacsfiles/ha-smart-heating/smart-heating-card.js`), storage vs YAML dashboards and removal of old `/local`/`/api` resources; the card file header shows the right version.
- Card (optimization stage 3): the 7-segment font is no longer inlined into every card render, the auto-detected signal sensor is cached and watched, the statistics of a finished day are loaded once, and the remaining hardcoded Ukrainian texts (minutes/hours/seconds, dialogs, tooltips, empty chart) are translated to English.
- Fix: an error while drawing the card no longer escapes into Home Assistant, where it showed only the generic "Configuration error". The card now shows a short translated message with the real cause, and the error is written to the browser console.
- Fix: the shutdown failsafe now runs as a Home Assistant shutdown job, before integrations such as MQTT/Zigbee2MQTT disconnect. Previously the `turn_off` for contact 1 could be lost on restart. Contact 2 is kept as it is on shutdown by default (`shutdown_contact_2: keep`); saved settings are unchanged.

## 1.0.8 — 2026-09-22

- Re-enabled HTTP caching for the card file (`cache_headers=True`); the versioned `?v=&build=` query string already forces a fresh download whenever the file actually changes, so this only removes an unnecessary full re-download on every dashboard load.
- Settings saved to Home Assistant storage (programs, contacts, target/min/max temperature, shutdown behavior) are now written with a 2-second debounce (`Store.async_delay_save`) instead of on every single change; a pending write is still flushed synchronously when Home Assistant shuts down, so nothing is lost.
- Removed dead imports (`DEFAULT_HYSTERESIS`, `MIN_HYSTERESIS`, `MAX_HYSTERESIS`, `NumberEntity`) and a redundant timezone-naive fallback in the eco-program hour lookup.

## 1.0.5 — 2026-09-18

- Dedicated sensors now take priority over the `weather` entity for outdoor temperature, wind and precipitation; the weather entity is used only as a fallback. Wind also reuses the sensor's own `unit_of_measurement`.
- Precipitation text and precipitation icon now derive from the same source, so they can no longer disagree.
- Room humidity no longer falls back to the weather entity's outdoor humidity (it was shown under the "room humidity" label).
- Contact alert messages, the alert button tooltip, the contact badges ("HA"/"TIMER") and the default wind unit are localised instead of hardcoded Ukrainian; the coordinator now also exposes machine-readable alert data (`contact_N_alert_code/entity/state`).

- Room humidity now rounds to a whole number (no decimal part shown).
- Replaced the humidity icon (a plain "♢" glyph) with a proper droplet icon matching the other weather icons' style.
- Right-aligned the "Вологість в кімнаті" label and its value.
- Right-aligned the "Схема підключення" title and the scheme-card block itself (a single card, when only one contact is configured, now sits against the right edge instead of stretching/centering across the full width).
- Wind speed now always shows one decimal place plus its unit, even at exactly zero (e.g. "0.0 м/с"), and always shows a unit (defaults to "м/с") even when the wind source is a plain sensor with no unit attribute.

- Removed the "Ентіті погоди" (weather entity) picker from the visual editor's "Основне" tab. That tab only selects which Smart Heating device the card points to; the weather entity is chosen when the device itself is created or edited (the integration's own config/options flow), so a second picker on the card was a confusing duplicate. The card still renders weather data supplied by the device entity's attributes as before.
- Fixed: the integration failed to load entirely. `number.py` imported `RestoreNumber` from `homeassistant.helpers.restore_state`, but that class actually lives in `homeassistant.components.number`. The bad import crashed loading of the whole platform batch (`climate`, `number`, `switch`), so the config entry failed setup with "Error setting up entry ... for smart_heating" and no entities were created. Verified the fix against a real Home Assistant 2025.1.4 test instance: the entry now loads (`ConfigEntryState.LOADED`) with all climate/number/switch entities and services registered.
- Read outdoor temperature, wind speed, wind units, and weather condition directly from the configured Home Assistant `weather` entity while preserving existing fallbacks.
- Include the configured weather entity in watched state updates so weather changes refresh the card.
- Make the settings-window language preference authoritative and keep the visual editor synchronized with it.
- Add a clearable weather entity picker to the visual editor.
- Remove the duplicate extra-JS loader and keep the canonical Lovelace resource path as the single loading mechanism.
- Add regression coverage for weather-entity rendering, language persistence, and resource-loader uniqueness.

## 1.0.4 — 2026-09-18

New 24-hour heating schedule programs, quick Eco timer, relay reverse feedback verification, performance optimizations, and UI refinements.

### Added

- **24-hour Heating Schedules (Button 2)**: Full-screen modal to configure hourly heating programs.
  - Supports Target (Comfort) and Eco temperatures for all 24 hours of the day.
  - Interactive 24-hour visual blocks with quick toggles and presets (All Target, All Eco, Day/Night).
  - P1 default schedule + "+ Add Program" button to create unlimited custom programs (P2, P3...).
  - Active program radio selection with immediate coordinator synchronization via `smart_heating.set_program`.
  - Active program badge (`P1`, `P2`, `ECO`) on Button 2 and dynamic indicator pill on the main screen (hidden when inactive).
- **Quick Eco Timer**: Temporary Eco mode for 30m, 1h, 2h, 4h, 8h, or until midnight with countdown display and automatic reversion.
- **Relay Feedback Verification**: Tracks physical relay status against desired states. Generates warning alerts if actual state does not match desired state after configurable timeout (5–60s).
- **Relay Verification Timeout Slider**: Configurable in settings modal and synchronized with backend via `smart_heating.set_relay_timeout`.
- **Eco Temperature Control**: Dedicated `HeatingEcoTarget` slider number entity automatically created when the device is set up.
- **IntersectionObserver Resource Saver**: Pauses re-renders, timers, and heavy CSS animations whenever the card is hidden or visible less than 10%, drastically cutting CPU/battery consumption on mobile and background dashboards.

### Changed & Fixed

- **Fixed JS Syntax Error**: Removed dangling commas from dictionary keys that caused configuration and card load failures.
- **Realistic Blue Flame Icon**: Redesigned the top-left brand icon from a teardrop shape into an unmistakable multi-tongue flame with an inner core.
- **Default Language**: Card and visual editor now default to English (`en`).
- **Clean Central Panel Button**: Removed persistent bright glow/border highlight from the central button on the bottom control panel.
- **Identical Card Mirrors**: Packaged and root card distributions strictly synchronized.

## 1.0.3 — 2026-09-16

Full audit of the integration and the card: bug fixes, dead-code removal, a rebuilt visual editor and real CI.

### Fixed

- The "Icon size" slider in the Climate tab's "Buttons" block had no effect: two later CSS rules hardcoded the +/− button icon `font-size`, overriding the configurable `--adjust-icon-size` variable. Those overrides are removed, so the slider now controls the actual icon size.
- The outdoor-temperature icon was a generic compass-like glyph; replaced with a clear thermometer icon so it reads unambiguously as outdoor air temperature.
- The precipitation icon is now dynamic: when the "Ентіті опадів" field points at a weather entity, its condition (sunny, cloudy, rainy, snowy, lightning, fog, windy, hail, etc.) picks a matching icon instead of always showing a static rain cloud. Unrecognized or numeric values keep the original rain-cloud icon.
- Renamed the "Підключення" tab to "Керування".
- Removed the "Група підключення" editor block: it only moved the scheme section's title text, disconnected from the actual scheme cards, and had no other effect. The underlying dead `group-connection` CSS rule and class were removed with it.
- Removed the "Активна схема" (direct/old programmer/parallel) chooser from the editor; the boiler-control scheme selection is being redesigned.
- Removed the "Кнопки, іконки та написи" block from the Panel tab: it duplicated the "Група нижньої панелі" block's horizontal/vertical/size controls (same `.group-panel` element). In its place there is now a single "Розмір кнопок" slider that scales each bottom-panel button individually around its own center, instead of the whole panel scaling as one block.
- The five bottom-panel buttons sat in grid columns sized to each control's own label width (`repeat(5,auto)`), so a short label like "ЖИВЛЕННЯ" left its button closer to the left edge than a long one like "НАЛАШТУВАННЯ" left its button to the right edge. The columns are now equal-width (`repeat(5,1fr)`), so the row of buttons is evenly centered regardless of label length.
- Brought `tests/test_repository_contract.py` back in sync with the card: `test_every_positionable_block_has_editor_controls` no longer expects controls for `header`/`humidity_int`/`humidity_dec`/`humidity_unit` (dropped in earlier edits), and `test_visibility_toggles_are_declared` no longer expects the removed `room_int_visible` toggle.
- The "Buttons, icons and labels" controls on the Panel tab wrote `panel-buttons_x/_y/_s` (with a dash) while the card read `panel_buttons_x/_y/_s` (with an underscore). Those three sliders did nothing; they work now.
- The active connection scheme was hardcoded to the first card in the markup, so the `connection_mode` setting had no visible effect.
- The flame effect lit up whenever the climate mode was `heat`, not when the boiler was actually firing. The card now reads the integration's `heating` attribute, falling back to `hvac_action` and then to the raw mode.
- `_toggle` wrote the editor's open/closed section state to `localStorage` but never read it back, so sections always reopened in their default state.
- `SmartHeatingOptionsFlow.__init__` assigned `self.config_entry`, which is deprecated and slated for removal in Home Assistant 2025.12.
- Changing the options (target temperature, hysteresis) had no effect until Home Assistant was restarted. The entry now reloads automatically.
- Non-numeric sensor states could raise `TypeError` while reading the room temperature; both `TypeError` and `ValueError` are handled.

### Changed

- The card no longer rebuilds its shadow DOM on every `hass` update — only when one of the entities it actually displays changes. The clock updates on its own 10-second timer instead of forcing a full re-render.
- The visual editor was rebuilt around a single `SH_DEFAULTS` table (default values used to be duplicated in three places and had drifted apart). It now has nine sections — General, Layout, Header, Climate, Humidity, Weather, Connection, Panel, Visual effects — with 94 sliders, 10 toggles and 5 entity fields, covering every setting the card reads.
- New controls that previously had no UI at all: content row offset, button diameter, current-temperature digit spacing and decimal size, the humidity integer/decimal/percent blocks, and the humidity entity.
- `strings.json` is now English and real `translations/en.json` + `translations/uk.json` files were added, so the config flow follows the Home Assistant interface language.
- The climate entity reports `hvac_action` (heating / idle / off) and supports the `turn_on` / `turn_off` climate services.
- The −/+ buttons respect the entity's `min_temp`, `max_temp` and `target_temp_step` instead of always stepping by 0.5.
- Added `getStubConfig` so the card renders a preview in the card picker, and Escape now closes the settings modal.
- Minimum supported Home Assistant version is 2024.11.0.

### Removed

Dead code with no runtime effect: the `read()` and `_emitCardConfig()` methods; the `leftScale` / `centerScale` / `rightScale` / `roomScale` / `targetScale` variables and the `--left-scale`, `--center-scale`, `--right-scale`, `--room-scale`, `--panel-scale` custom properties (no stylesheet read them); the `flame-pulse` keyframes; the `.boiler-effect`, `.tab-content`, `.brand .rule`, `.dial .label`, `.dial .target-label` and `.control+.control` rules; the empty `<div class="rule">`; the `compact` class, which also forced a layout reflow via `offsetWidth` on every render; duplicate `.flame-outer` / `.flame-inner` declarations; the `uiTr` alias and unused dictionary keys; the unused `Platform` import and the `from .const import *` wildcard.

### Tooling

- CI now runs hassfest and the HACS action, and `tests/card_smoke.mjs` renders the card and the editor in a headless DOM, asserting that every block the card positions has matching editor controls — exactly the check that would have caught the `panel-buttons` bug.
- The repository contract tests check structure (version consistency across manifest/loader/card, translation coverage, custom properties that are read but never set) instead of pinning exact minified substrings.

### Note

The behaviour of `available` on the climate entity is deliberately unchanged: the entity stays available when the room sensor drops out, so the card does not grey out on every brief sensor outage.

## 1.0.2 — 2026-09-16

- Fixed: adjusting the current-temperature block's position or size on the Climate tab no longer affects the central dial's own rendering. The current-temperature text was nested inside the dial's transformed subtree, so the dial's position/scale compounded onto it; its transform now cancels the dial's own translate/scale, making the two fully independent (visual output is unchanged at default settings).
- Removed the reset ("↺") button next to every switch across all editor tabs; the switches themselves are now right-aligned in their row.
- Fixed the "Відстань між цифрами" (digit spacing) control in the Climate tab's Target temperature block: a later CSS override rule was hardcoding `letter-spacing:0` on the target digits, silently cancelling the setting.
- Added a new "Відстань до знаку" (gap before the degree sign) control in the Target temperature block, replacing the previous fixed literal-space gap (which was noticeably large) with a configurable, tighter default.

- Fixed: the "Device name" field in the Entities tab now renders on the card (brand title), instead of always showing the hardcoded "HEAT" label.
- Fixed: the "Card ratio (W/H)" control in the Layout tab used a fixed 600×400 logical canvas to compute the uniform UI scale, so changing the ratio away from the 1.5 default made `cqw`/`cqh`-based element offsets (icons, dial, text blocks) drift out of sync with plain-percentage-based elements. The logical canvas height now follows the configured ratio, so every block repositions consistently and the card's internal layout no longer distorts when the ratio changes.
- Renamed the Layout tab title from "Розкладка" to "РОЗКЛАДКА".
- Fixed: restored the "Room humidity" block (visibility toggle, horizontal/vertical position, size) in the Climate editor tab, bound to its own `humidity_x`/`humidity_y`/`humidity_s`/`humidity_visible` keys. It no longer shares config with the central dial (`dial_x`/`dial_y`/`dial_s`), so adjusting humidity parameters never changes the central-circuit dial's position, size, or any other setting.
- Reworked the card skin to closely match the supplied reference dashboard: wide 3:2 framing, layered metal housing, inset screen, orange/steel dial, dense side metrics, connection cards, and a five-button lower control rail.
- Preserved all existing entities, controls, editor settings, hysteresis behavior, responsive aspect-ratio handling, and card resource registration.
- Added finite-value validation for the aspect-ratio setting, height-aware compact rendering for extreme ratios, and aligned runtime flame defaults with the editor.
- Verified power and temperature-adjustment service calls in a browser harness across wide, medium, and narrow layouts.
- Reworked the climate circle position to use percentage coordinates relative to the screen container, keeping it stable when the card is resized.
- Isolated room-humidity positioning from climate-group positioning so moving the circle no longer moves the humidity block.
- Replaced width-based vertical offsets with `cqh` coordinates and added uniform card scaling, preserving relative placement from very small to large cards without a breakpoint jump.
- Fixed editor range `input`/`change` handling and immutable configuration updates so every slider and `+/-` control reliably changes and emits its setting.
- Renamed the visual-editor `Device` tab to `Entities` and added a `Layout` tab for card ratio and corner radius.
- Removed the decorative orange header line and separated controls for the header vertical offset, name, icon, date, current time, signal level, and retained line offset.
- Moved the Climate tab directly after Header, expanded group and dial scaling beyond 1.5, and refined current/target temperature typography and +/- button controls.
- Removed humidity, target-entity, hysteresis, and integer-temperature visibility controls from the Climate tab; changed the card resource build identifier to force Home Assistant cache refresh.
- Fixed a runtime `oneDecimal` initialization error that prevented the card from rendering after the climate controls update.
- Restored the movable gradient header line while hiding only the thick orange brand rule; fixed decimal ratio display, card-radius updates, grouped header controls, temperature labels, and extended +/- spacing and icon-size ranges.
- Grouped all current-temperature, target-temperature, and +/- controls into labeled Climate blocks and added per-slider reset-to-default buttons.
- Refined the Climate editor so Current temperature contains only its requested controls, while target typography controls remain grouped with Target temperature; added reset-to-default buttons for toggles and made reset values independent from saved values.
- Fixed card-radius application and removed the actual thick orange header border; made the whole header Y-only, separated brand and date/time group offsets, and kept time changes from moving the date or signal.
- Refreshed the Home Assistant card resource build identifier so the same v1.0.2 tag is fetched after these fixes.
- Applied card radius through the actual `ha-card` variable, moved the entire header shell vertically together with the gradient line, and separated the date/time group from the signal indicator.
- Fixed the later reference-skin `ha-card` rule that was overriding the configurable radius, while retaining container-relative sizing for layout coordinates when the card ratio changes.
- Added a final layout override to neutralize the legacy UI-scale transform, keep the device anchored to the card bounds, and apply ratio/radius directly to the visible outer card.
- Made Lovelace resource lifecycle prefix-independent: legacy `/hacsfiles`, `/api`, and old `/local` card URLs are recognized by filename, migrated to the canonical resource, and duplicate resources are removed; removal cleans up all matching card resources.
- Added a compatibility static route for the legacy HACS card path and separated the top-left device name container from its adjacent icon so editor controls affect only their intended element.
- Switched the card to one canonical HACS resource, `/hacsfiles/ha-smart-heating/smart-heating-card.js`, removed `/local` and extra-JS registration, and served the bundled font from the same HACS endpoint.
- Stabilized the card canvas for ratio changes by removing the nested screen aspect-ratio constraint, anchoring the device to the card bounds, and using fixed relative 30%/40%/30% columns for the main objects.
- Reworked resource delivery to use exactly one canonical HACS-style URL without `/local`, `/api` card routes, or extra-JS registration; the card font now uses the same endpoint.
- Restored the fixed 600×400 logical canvas: the layout override no longer redeclares `.device` with `transform:none`, and `--ui-scale` can grow up to `10` so all `cqw`/`cqh` coordinates scale uniformly at larger card sizes.
- Documented the manual resource replacement required for YAML-mode Lovelace dashboards, where integrations cannot write the dashboard resource store.

## 1.0.1 — 2026-09-16

- Fixed the runtime card copy and added CI validation to keep both card sources synchronized.
- Moved visibility toggles before the blocks they control.
- Made the control-panel mask fill the complete panel width and height across orientations.
- Reworked the heating effect into configurable animated flame tongues emerging behind the dial.
- Preserved effect position, scale, enable/disable, and opacity controls.
- Restored climate state after Home Assistant restarts.
- Added repository tests, brand assets, and HACS/GitHub metadata.
- Preserved the configured screen aspect ratio for the complete card at every width.
- Fixed bottom-panel controls being clipped by the panel mask.

## 1.0.0

- Initial public release.
