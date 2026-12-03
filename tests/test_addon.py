"""Translation, key binding and credits behaviour, run as Lua 5.1 against OpenMap's own code."""
from pathlib import Path
import json
import re
import unittest

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "addon/AAzerothOpenMap"
PINNED = ROOT / ".cache/openmap-fa2df50540b31a25c8b4e5ae632e3edc444b2932/OpenMap"
CHECKOUT = PINNED
CATALOGUE = json.loads((ROOT / "locales/csCZ.json").read_text(encoding="utf-8"))
# Same placeholder grammar as scripts/catalog.py (OpenMap's tools/locale/translate.py).
SPEC = re.compile(r"%(?:(\d+)\$)?([-+ #0]*\d*(?:\.\d+)?)([sdfgixXcq%])")
SAMPLE = {"s": '"Text"', "q": '"Text"', "d": "3", "i": "3", "f": "1.5", "g": "1.5",
          "x": "255", "X": "255", "c": "65"}

STUBS = r'''
function CreateFrame() return {SetScript = function() end, RegisterEvent = function() end} end
C_AddOns = {GetAddOnMetadata = function() return "0.8.16" end}
'''


def runtime_keys():
    return {key: value for key, value in CATALOGUE.items() if not key.startswith("@")}


class OpenMapRuntime(unittest.TestCase):
    """OpenMap's real Core.lua (its ns.L) with a stub of the client, then our files."""

    def setUp(self):
        core = PINNED / "Core.lua"
        if not core.exists():
            self.skipTest("pinned OpenMap Core.lua missing: run python3 scripts/catalog.py fetch")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(STUBS)
        self.ns = self.lua.eval('{Client = "Forever"}')
        self.lua.execute(core.read_text(encoding="utf-8"), "OpenMap", self.ns)

    def run_ours(self, name):
        path = ADDON / name
        if not path.exists():
            self.skipTest(f"{name} not generated yet")
        self.lua.execute(path.read_text(encoding="utf-8"), "AAzerothOpenMap", self.lua.table())


class TranslationTests(OpenMapRuntime):
    def test_czech_for_translated_keys_and_english_fallback(self):
        catalogue = runtime_keys()
        if not catalogue:
            self.skipTest("locales/csCZ.json has no translations yet")
        self.run_ours("Translations.lua")
        L = self.lua.eval("OpenMap.L")
        for key, value in catalogue.items():
            self.assertEqual(L[key], value, key)
        self.assertEqual(L["A text OpenMap has never had"], "A text OpenMap has never had")
        self.assertTrue(self.lua.eval("function(ns) return OpenMap == ns end")(self.ns))

    def test_inert_without_openmap(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        for name in ("Translations.lua", "Bindings.lua", "Credits.lua"):
            path = ADDON / name
            if path.exists():
                lua.execute(path.read_text(encoding="utf-8"), "AAzerothOpenMap", lua.table())
        self.assertIsNone(lua.eval("OpenMap"))


class FormatTests(unittest.TestCase):
    """Every Czech value formats in Lua 5.1 with arguments its own specifiers ask for."""

    def test_values_format_in_lua_51(self):
        catalogue = runtime_keys()
        if not catalogue:
            self.skipTest("locales/csCZ.json has no translations yet")
        lua = LuaRuntime(unpack_returned_tuples=True)
        fmt = lua.eval("function(text, ...) return pcall(string.format, text, ...) end")
        for key, value in catalogue.items():
            for text in (key, value):
                with self.subTest(text=text):
                    specs = [m for m in SPEC.finditer(text) if m[3] != "%"]
                    if not specs:
                        continue
                    if any(m[1] for m in specs):
                        # WoW's own format takes %1$s; Lua 5.1's does not: reorder and check ours.
                        numbered = [int(m[1]) if m[1] else i + 1 for i, m in enumerate(specs)]
                        plain = SPEC.sub(lambda m: "%" + m[2] + m[3], text)
                        args = [lua.eval(SAMPLE[specs[i][3]]) for i in range(len(specs))]
                        by_number = {n: args[i] for i, n in enumerate(numbered)}
                        ordered = [by_number[n] for n in numbered]
                        self.assertEqual(sorted(set(numbered)), list(range(1, max(numbered) + 1)), text)
                        ok, result = fmt(plain, *ordered)
                    else:
                        ok, result = fmt(text, *[lua.eval(SAMPLE[m[3]]) for m in specs])
                    self.assertTrue(ok, f"{text!r}: {result}")

    def test_positional_specifiers_are_substituted_by_our_own_check(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        ok, _ = lua.eval("function() return pcall(string.format, '%2$s %1$s', 'a', 'b') end")()
        self.assertFalse(ok, "Lua 5.1 rejects positional specifiers; the check above must not call it with them")


class BindingTests(OpenMapRuntime):
    def english_bindings(self):
        source = (ADDON / "Bindings.lua").read_text(encoding="utf-8")
        table = source.split("local BINDINGS = {", 1)[1].split("}", 1)[0]
        return dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', table))

    def test_english_list_matches_openmaps_panel(self):
        panel = PINNED / "Map/Panel.lua"
        if not panel.exists():
            self.skipTest("pinned OpenMap Map/Panel.lua missing: run python3 scripts/catalog.py fetch")
        text = panel.read_text(encoding="utf-8")
        loop = re.search(r"for key, text in pairs\(\{(.*?)\}\) do\s*\n\s*_G\[\"BINDING_NAME_OPENMAP_\" \.\. key\]",
                         text, re.S)
        self.assertIsNotNone(loop, "Panel.lua no longer names its bindings in the known loop")
        upstream = dict(re.findall(r'(\w+)\s*=\s*L\["([^"]*)"\]', loop[1]))
        self.assertEqual(self.english_bindings(), upstream)

    def test_only_openmaps_own_english_names_are_renamed(self):
        self.run_ours("Translations.lua")
        english = self.english_bindings()
        for key, text in english.items():
            self.lua.globals()["BINDING_NAME_OPENMAP_" + key] = "OpenMap: " + text
        self.lua.globals().BINDING_NAME_OPENMAP_MENU = "Another addon's name"
        self.lua.globals().BINDING_NAME_OPENMAP_PIN = "OpenMap: Drop a pin (newer)"
        self.run_ours("Bindings.lua")
        L = self.lua.eval("OpenMap.L")
        for key, text in english.items():
            name = self.lua.globals()["BINDING_NAME_OPENMAP_" + key]
            if key == "MENU":
                self.assertEqual(name, "Another addon's name")
            elif key == "PIN":
                self.assertEqual(name, "OpenMap: Drop a pin (newer)")
            else:
                self.assertEqual(name, "OpenMap: " + L[text], key)
                if text in CATALOGUE:
                    self.assertEqual(name, "OpenMap: " + CATALOGUE[text])


class CreditsTests(OpenMapRuntime):
    def snapshot(self, value):
        if isinstance(value, str) or value is None:
            return value
        return [self.snapshot(value[i]) for i in range(1, len(value) + 1)]

    def test_catalogue_texts_in_nested_credits_become_czech_and_names_stay(self):
        credits = CHECKOUT / "Credits.lua"
        if not credits.exists():
            self.skipTest("pinned OpenMap files missing: run python3 scripts/catalog.py fetch")
        # OpenMap's own order: Credits.lua runs while OpenMap loads, before our translation.
        self.lua.execute(credits.read_text(encoding="utf-8"), "OpenMap", self.ns)
        before = self.snapshot(self.lua.eval("OpenMap.Credits"))
        self.run_ours("Translations.lua")
        self.run_ours("Credits.lua")
        after = self.snapshot(self.lua.eval("OpenMap.Credits"))
        translated = 0

        def compare(old, new, depth):
            nonlocal translated
            if isinstance(old, list):
                self.assertIsInstance(new, list)
                self.assertEqual(len(old), len(new))
                for a, b in zip(old, new):
                    compare(a, b, depth + 1)
            elif old in CATALOGUE:
                self.assertEqual(new, CATALOGUE[old], old)
                translated += old != new
            else:
                self.assertEqual(new, old, "a text outside the catalogue (a name) changed")

        compare(before, after, 0)
        self.assertGreater(translated, 0)
        # Headings (depth 2), people (depth 4) and descriptions all appear in the list.
        self.assertEqual(after[0][1][0][0], "Ji Unit (RP-PvP Horde)")
        self.assertEqual(after[1][1][0][0], "Santiago Reyes")
        if "Made by" in CATALOGUE:
            self.assertEqual(after[0][0], CATALOGUE["Made by"])
        description = before[1][1][0][1]
        if description in CATALOGUE:
            self.assertEqual(after[1][1][0][1], CATALOGUE[description])


if __name__ == "__main__":
    unittest.main()
