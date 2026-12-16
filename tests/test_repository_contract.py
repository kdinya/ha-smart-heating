"""Repository-level checks that do not require Home Assistant to be installed.

These tests deliberately check *structure* — that the two card copies match, that
the version is consistent everywhere, that the editor exposes every positionable
block, and that no stylesheet reads a custom property nobody sets. They do not
pin exact minified substrings: that turned every refactor into a test rewrite.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/smart_heating"
CARD = ROOT / "www/smart-heating-card.js"
BUNDLED_CARD = COMPONENT / "www/smart-heating-card.js"

#: Blocks that get a --<id>-x / -y / -s triplet from the card.
#: 1.1.0 redesign: the left/right blocks are laid out as rails (lb_/rb_ sliders), the rest are placed.
GROUPS = ("climate", "panel")
ITEMS = ("room", "target", "adjust", "power", "effect")


def card_source() -> str:
    return CARD.read_text()


def manifest() -> dict:
    return json.loads((COMPONENT / "manifest.json").read_text())


class PackagingTests(unittest.TestCase):
    """What HACS and Home Assistant need to find in the repository."""

    def test_card_copies_are_identical(self):
        self.assertEqual(CARD.read_bytes(), BUNDLED_CARD.read_bytes())

    def test_required_files_exist(self):
        for path in ("hacs.json", "README.md", "LICENSE", "CHANGELOG.md"):
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertTrue((COMPONENT / "brand/icon.png").is_file())
        self.assertTrue((COMPONENT / "translations/uk.json").is_file())

    def test_hacs_manifest_uses_known_keys(self):
        hacs = json.loads((ROOT / "hacs.json").read_text())
        allowed = {
            "name", "content_in_root", "filename", "country", "homeassistant",
            "hacs", "persistent_directory", "render_readme", "zip_release",
        }
        self.assertEqual(hacs["name"], "Smart Heating")
        self.assertFalse(set(hacs) - allowed, "unknown keys in hacs.json")

    def test_manifest_is_release_ready(self):
        data = manifest()
        self.assertRegex(data["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(data["domain"], "smart_heating")
        self.assertEqual(data["integration_type"], "device")
        self.assertTrue(data["config_flow"])
        self.assertIn("frontend", data["dependencies"])
        self.assertIn("http", data["dependencies"])

    def test_every_declared_platform_has_a_module(self):
        init = (COMPONENT / "__init__.py").read_text()
        platforms = re.search(r"PLATFORMS = \[([^\]]*)\]", init).group(1)
        found = re.findall(r'"([a-z_]+)"', platforms)
        self.assertTrue(found)
        for platform in found:
            self.assertTrue((COMPONENT / f"{platform}.py").is_file(), platform)

    def test_translations_cover_every_string(self):
        def leaves(blob, prefix=""):
            found = set()
            for key, value in blob.items():
                if isinstance(value, dict):
                    found |= leaves(value, f"{prefix}{key}.")
                else:
                    found.add(f"{prefix}{key}")
            return found

        expected = leaves(json.loads((COMPONENT / "strings.json").read_text()))
        translations = sorted((COMPONENT / "translations").glob("*.json"))
        self.assertTrue(translations)
        for path in translations:
            self.assertEqual(leaves(json.loads(path.read_text())), expected, path.name)

    def test_every_translated_field_is_a_real_config_key(self):
        const = (COMPONENT / "const.py").read_text()
        names = set(re.findall(r'CONF_[A-Z_0-9]+ = "([a-z_0-9]+)"', const))
        strings = json.loads((COMPONENT / "strings.json").read_text())
        labelled = set(strings["config"]["step"]["user"]["data"])
        labelled |= set(strings["options"]["step"]["init"]["data"])
        self.assertTrue(labelled <= names, labelled - names)


class VersionTests(unittest.TestCase):
    """The version must agree across the manifest, the loader and the card."""

    def test_card_version_matches_manifest(self):
        init = (COMPONENT / "__init__.py").read_text()
        version = manifest()["version"]
        self.assertEqual(re.search(r'CARD_VERSION = "([^"]+)"', init).group(1), version)
        self.assertEqual(
            re.search(r"const SH_VERSION = '([^']+)'", card_source()).group(1), version
        )

    def test_card_build_marker_ends_with_a_number(self):
        """scripts/publish.sh bumps the trailing digits to bust the browser cache."""
        init = (COMPONENT / "__init__.py").read_text()
        self.assertRegex(init, r'CARD_BUILD = "[A-Za-z0-9._-]+\d"')

    def test_card_weather_entity_and_language_contract(self):
        source = card_source()
        self.assertIn("this.config?.weather", source)
        self.assertIn("a.temperature", source)
        self.assertIn("a.wind_speed", source)
        self.assertIn("SH_READ_STORE(SH_LANG_KEY)", source)
        self.assertIn("this.config?.language", source)

    def test_card_resource_url_carries_version_and_build(self):
        init = (COMPONENT / "__init__.py").read_text()
        self.assertIn("?v={CARD_VERSION}&build={CARD_BUILD}", init)
        # One URL for the resource and the boot preload, so the browser loads the module once.
        self.assertEqual(init.count("?v={CARD_VERSION}&build={CARD_BUILD}"), 1)
        self.assertEqual(init.count("add_extra_js_url(hass,"), 1)


    def test_card_is_preloaded_with_the_resource_url(self):
        """The frontend loads the card at boot, from the same URL as the Lovelace resource."""
        init = (COMPONENT / "__init__.py").read_text()
        self.assertIn("add_extra_js_url(hass, _card_url())", init)
        # The Lovelace resource is the retrying loader, which imports the same card URL.
        self.assertIn("url = _loader_url()", init)
        self.assertIn("import(location.origin+'{_card_url()}'", init)
        self.assertIn("frontend", manifest()["dependencies"])


class CardContractTests(unittest.TestCase):
    """Structural guarantees about the Lovelace card."""

    def test_custom_element_and_editor_are_registered(self):
        card = card_source()
        self.assertIn("customElements.define('smart-heating-card',", card)
        self.assertIn("customElements.define('smart-heating-card-editor',", card)
        self.assertIn("static getConfigElement()", card)
        self.assertIn("static getStubConfig(", card)

    def test_card_calls_only_supported_climate_services(self):
        services = set(re.findall(r"callService\('climate','([a-z_]+)'", card_source()))
        self.assertEqual(services, {"set_hvac_mode", "set_temperature"})

    def test_every_positionable_block_has_editor_controls(self):
        card = card_source()
        placed = set(re.findall(r"this\._place\('([a-z_0-9]+)'\)", card))
        placed |= set(re.findall(r"this\._element\('[^']*','([a-z_0-9]+)'\)", card))
        for prefix in GROUPS + ITEMS:
            self.assertIn(prefix, placed, f"{prefix} has no horizontal/vertical/size controls")

    def test_editor_prefixes_use_underscores(self):
        """A dash in a prefix silently writes a config key the card never reads."""
        card = card_source()
        for match in re.finditer(r"this\._(?:place|element)\((?:'[^']*',)?'([^']+)'\)", card):
            self.assertNotIn("-", match.group(1), match.group(1))

    def test_scalar_sliders_are_declared(self):
        keys = set(re.findall(r"this\._ctrl\('[^']*','([a-z_0-9]+)'", card_source()))
        for key in (
            "screen_aspect_ratio", "card_radius", "row_offset_y",
            "adjust_gap", "adjust_icon_size", "adjust_button_size",
            "room_letter_spacing", "room_decimal_size", "room_unit_size",
            "target_letter_spacing", "target_decimal_size", "target_unit_size",
            "target_unit_gap", "panel_h", "panel_btn_gap", "effect_opacity",
            "blocks_opacity", "panel_opacity", "send_delay",
            "lb_width", "lb_height", "lb_gap", "rb_width", "rb_height", "rb_gap",
        ):
            self.assertIn(key, keys, key)

    def test_visibility_toggles_are_declared(self):
        keys = set(re.findall(r"this\._toggle\('[^']*','([a-z_0-9]+)'\)", card_source()))
        for key in (
            "humidity_visible", "outdoor_visible", "wind_visible", "rain_visible",
            "room_dec_visible", "room_unit_visible",
            "target_dec_visible", "target_unit_visible", "effect_enabled",
        ):
            self.assertIn(key, keys, key)

    def test_no_custom_property_is_read_without_a_value(self):
        card = card_source()
        # Provided by the Home Assistant theme, not by this card.
        emitted = {"--primary-text-color", "--divider-color", "--card-background-color"}
        emitted |= {f"--{name}" for name in re.findall(r"--([a-z-]+):", card)}
        # Theme tokens are set at runtime: --sh-<camelCase key as kebab-case> from SH_DESIGN_TOKENS.
        tokens = card[card.index("const SH_DESIGN_TOKENS"):card.index("});", card.index("const SH_DESIGN_TOKENS"))]
        emitted |= {"--sh-" + re.sub(r"[A-Z]", lambda m: "-" + m.group(0).lower(), key)
                    for key in re.findall(r"\b([a-z][A-Za-z]*):", tokens)}
        for prefix in GROUPS + ITEMS:
            dashed = prefix.replace("_", "-")
            emitted |= {f"--{dashed}-{axis}" for axis in "xys"}
        missing = sorted(
            {
                match.group(1)
                for match in re.finditer(r"var\((--[a-z-]+)(,[^)]*)?\)", card)
                if match.group(2) is None and match.group(1) not in emitted
            }
        )
        self.assertFalse(missing, f"read but never set and no fallback: {missing}")

    def test_browser_storage_goes_through_guarded_helpers(self):
        card = card_source()
        # Every localStorage access lives in the two guarded helpers (read also migrates beta keys once).
        start = card.index("const SH_READ_STORE")
        end = card.index("const SH_GET_STORE_JSON")
        self.assertEqual(card.count("localStorage."), card[start:end].count("localStorage."))
        self.assertIn("const SH_READ_STORE", card)
        self.assertIn("const SH_WRITE_STORE", card)

    def test_card_does_not_rerender_on_every_hass_update(self):
        card = card_source()
        self.assertIn("_shouldRender(previous,value)", card)
        self.assertIn("_watchedEntities()", card)

    def test_defaults_have_a_single_source_of_truth(self):
        self.assertEqual(card_source().count("const SH_DEFAULTS"), 1)


class CoordinatorContractTests(unittest.TestCase):
    """Guards against the control loop silently ignoring schedules/eco.

    A selected program (or an active eco timer) only changes the
    displayed 'effective_target_temperature' attribute; nothing enforces
    that the hysteresis comparison in evaluate() actually reads it
    instead of the raw manually-set target_temperature. That gap once
    shipped and made program selection a no-op for real heating
    behaviour, so it is pinned here structurally.
    """

    def _evaluate_body(self) -> str:
        source = (COMPONENT / "coordinator.py").read_text()
        match = re.search(r"def evaluate\(self(?:, only_if_changed: bool = False)?\) -> None:(.*?)\n    @callback", source, re.S)
        self.assertIsNotNone(match, "evaluate() not found in coordinator.py")
        return match.group(1)

    def test_evaluate_reads_effective_target_temperature(self):
        body = self._evaluate_body()
        self.assertIn("self.effective_target_temperature", body)

    def test_evaluate_does_not_compare_against_raw_target_directly(self):
        body = self._evaluate_body()
        self.assertNotRegex(
            body,
            r"room_temperature\s*(>=|<=)\s*self\.target_temperature\b",
            "hysteresis compared against the manual target, bypassing programs/eco timer",
        )

    def test_effective_target_temperature_considers_eco_timer_and_program(self):
        source = (COMPONENT / "coordinator.py").read_text()
        match = re.search(
            r"def effective_target_temperature\(self\).*?\n(    def |\n    @property)", source, re.S
        )
        self.assertIsNotNone(match, "effective_target_temperature not found")
        body = match.group(0)
        self.assertIn("self.eco_timer_until", body)
        self.assertIn("self.active_program", body)

    def test_effective_target_temperature_falls_back_to_manual_target_when_none_selected(self):
        """When no program is selected, the thermostat uses the manual target temperature."""
        source = (COMPONENT / "coordinator.py").read_text()
        self.assertIn("return self.target_temperature", source)

class ConstantsTests(unittest.TestCase):
    """Ranges the integration enforces."""

    def _values(self) -> dict[str, float]:
        const = (COMPONENT / "const.py").read_text()
        return {k: float(v) for k, v in re.findall(r"([A-Z_]+) = ([0-9.]+)\n", const)}

    def test_temperature_range_is_sane(self):
        values = self._values()
        self.assertEqual(values["MIN_TARGET"], 5.0)
        self.assertEqual(values["MAX_TARGET"], 35.0)
        self.assertLess(values["MIN_HYSTERESIS"], values["MAX_HYSTERESIS"])

    def test_defaults_sit_inside_their_ranges(self):
        values = self._values()
        self.assertLessEqual(values["MIN_TARGET"], values["DEFAULT_TARGET"])
        self.assertLessEqual(values["DEFAULT_TARGET"], values["MAX_TARGET"])
        self.assertLessEqual(values["MIN_HYSTERESIS"], values["DEFAULT_HYSTERESIS"])
        self.assertLessEqual(values["DEFAULT_HYSTERESIS"], values["MAX_HYSTERESIS"])


if __name__ == "__main__":
    unittest.main()


class CardPaintIsolationTests(unittest.TestCase):
    """1.1.1 perf: texts that change on state updates sit on their own GPU layers and
    the block shapes are not re-measured on every update (tablet lag with live sensors)."""

    def setUp(self):
        self.card = (ROOT / "www" / "smart-heating-card.js").read_text()

    def test_changing_texts_have_own_layers(self):
        self.assertIn(".dial-content,.lb-in,.power-times{will-change:transform}", self.card)

    def test_layout_signature_is_set(self):
        self.assertIn("this._layoutSig=this._geomSig();", self.card)

    def test_date_formatters_are_cached(self):
        self.assertNotIn("toLocaleTimeString(", self.card)
        self.assertNotIn("toLocaleDateString(", self.card)
        self.assertIn("new Intl.DateTimeFormat(locale,opts)", self.card)
