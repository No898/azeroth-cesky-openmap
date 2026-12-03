"""Texts OpenMap stores while its files load (LateTexts.lua), checked against the pinned OpenMap.

The behaviour tests use WoW API stubs; they do not prove what the game draws."""
from pathlib import Path
import json
import re
import unittest

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "addon/AAzerothOpenMap"
PINNED = ROOT / ".cache/openmap-fa2df50540b31a25c8b4e5ae632e3edc444b2932/OpenMap"
CATALOGUE = json.loads((ROOT / "locales/csCZ.json").read_text(encoding="utf-8"))
SOURCE = (ADDON / "LateTexts.lua").read_text(encoding="utf-8")

# Every L[...] OpenMap 0.8.16 reads while its files load (outside any function), by file, and who
# puts it into Czech afterwards. KNOWN_ENGLISH stays English: the text is held in a local table
# only OpenMap's own closures reach (README, ARCHITECTURE).
HANDLED = {
    "Credits.lua": "Credits.lua",
    "Map/Panel.lua": "Bindings.lua and LateTexts.lua (menu tabs)",
    "Map/Sketch.lua": "LateTexts.lua (tools, inks)",
    "Map/Townsfolk.lua": "LateTexts.lua (mod.TOWNSFOLK)",
    "Map/Pins.lua": "LateTexts.lua (StaticPopupDialogs)",
    "Map/Report.lua": "LateTexts.lua (StaticPopupDialogs)",
}
KNOWN_ENGLISH = {
    ("Map/Paint.lua", "Fix this"), ("Map/Paint.lua", "Look into this"), ("Map/Paint.lua", "Idea"),
    ("Map/Pins.lua", "Gold"), ("Map/Pins.lua", "Red"), ("Map/Pins.lua", "Green"),
    ("Map/Pins.lua", "Blue"), ("Map/Pins.lua", "Purple"),
    ("Map/Pins.lua", "your group"), ("Map/Pins.lua", "your guild"),
    ("Map/Townsfolk.lua", "Rare Elite"), ("Map/Townsfolk.lua", "Rare"),
}

TOKENS = re.compile(
    r'--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
    r'|\b(function|end|do|repeat|until|if|for|while)\b|(?:ns\.)?L\[\s*"((?:\\.|[^"\\])*)"\s*\]', re.S)


def load_time_texts(path):
    """L["..."] read outside any function body: a small Lua block tracker, enough for OpenMap."""
    stack, found = [], []
    for match in TOKENS.finditer(path.read_text(encoding="utf-8")):
        word = match[3]
        if word == "function" or word == "if" or word == "repeat":
            stack.append(word)
        elif word in ("for", "while"):
            stack.append("loop")             # its own "do" opens nothing more
        elif word == "do":
            if stack and stack[-1] == "loop":
                stack[-1] = "loop-do"
            else:
                stack.append("do")
        elif word in ("end", "until"):
            if stack:
                stack.pop()
        elif match[4] is not None and "function" not in stack:
            found.append(match[4])
    return found


def lua_table(name):
    """A `local NAME = {...}` table of LateTexts.lua, as written there."""
    body = re.search(r"local %s = \{(.*?)\n\}" % name, SOURCE, re.S)
    if body is None:
        body = re.search(r"local %s = \{(.*?)\}\n" % name, SOURCE, re.S)
    return body[1]


def pinned(path):
    file = PINNED / path
    if not file.exists():
        raise unittest.SkipTest("pinned OpenMap missing: run python3 scripts/catalog.py fetch")
    return file.read_text(encoding="utf-8")


class UpstreamShape(unittest.TestCase):
    """What LateTexts.lua relies on is still in OpenMap 0.8.16 as pinned."""

    def test_every_load_time_text_is_handled_or_listed(self):
        if not PINNED.exists():
            self.skipTest("pinned OpenMap missing: run python3 scripts/catalog.py fetch")
        seen = set()
        for path in sorted(PINNED.rglob("*.lua")):
            relative = path.relative_to(PINNED).as_posix()
            for text in load_time_texts(path):
                seen.add((relative, text))
                if (relative, text) in KNOWN_ENGLISH:
                    continue
                self.assertIn(relative, HANDLED, f"{relative}: {text!r} read at load and not handled")
                self.assertIn(text, CATALOGUE, f"{relative}: {text!r} missing from the catalogue")
        self.assertTrue(KNOWN_ENGLISH <= seen, KNOWN_ENGLISH - seen)
        # The ones this change is for are among them.
        for text in ("On the map", "Pen", "Draw freely.", "Vendors", "First Aid", "Other trainers"):
            self.assertTrue(any(found == text for _, found in seen), text)

    def test_menu_tabs_match_panel(self):
        text = pinned("Map/Panel.lua")
        tabs = re.search(r"local TABS = \{(.*?)\n\}", text, re.S)
        self.assertIsNotNone(tabs)
        upstream = dict(re.findall(r'key = "(\w+)", name = L\["([^"]+)"\]', tabs[1]))
        ours = dict(re.findall(r'(\w+) = "([^"]+)"', lua_table("TABS")))
        self.assertEqual(ours, upstream)
        self.assertIn('menu = CreateFrame("Frame", "OpenMapMenu", map, "BackdropTemplate")', text)
        self.assertIn("menu.tabs[i] = b", text)
        self.assertIn("b.Text:SetText(t.name)\n\t\t\tb:SetWidth(math.max(84, b.Text:GetStringWidth() + 40))", text)
        setup = text.index("function mod:SetupPanel(worldMap)")
        self.assertLess(setup, text.index("menu.tabs[i] = b"))

    def test_tools_match_sketch(self):
        text = pinned("Map/Sketch.lua")
        tools = re.search(r"local TOOLS = \{(.*?)\n\}", text, re.S)
        self.assertIsNotNone(tools)
        upstream = {key: [name, tip] for key, name, tip in
                    re.findall(r'key = "(\w+)", name = L\["([^"]+)"\], tip = L\["([^"]+)"\]', tools[1])}
        ours = {key: [name, tip] for key, name, tip in
                re.findall(r'(\w+) = \{"([^"]+)", "([^"]+)"\}', lua_table("TOOLS"))}
        self.assertEqual(ours, upstream)
        self.assertEqual(len(ours), 6)
        for needle in ("tray = CreateFrame(\"Frame\", nil, map)", "tray.tools[#tray.tools + 1] = b",
                       "tray.inks = {}", "b.label:SetText(t.name)",
                       "b:SetScript(\"OnEnter\", function(self) Tip(self, t.name, t.tip) end)",
                       "b:SetScript(\"OnEnter\", function(self) Tip(self, ink[1]) end)",
                       "function mod:SetupSketch(worldMap)\n\tmap, sc = worldMap, worldMap.ScrollContainer\n\tCreateCatcher()\n\tCreateTray()"):
            self.assertIn(needle, text)

    def test_townsfolk_kinds_are_published(self):
        text = pinned("Map/Townsfolk.lua")
        self.assertIn("mod.TOWNSFOLK = KINDS", text)
        kinds = re.search(r"local KINDS = \{(.*?)\n\}", text, re.S)
        names = re.findall(r'name = ns\.L\["([^"]+)"\]', kinds[1])
        self.assertEqual(len(names), 25)
        for name in names:
            self.assertIn(name, CATALOGUE)

    def test_popups_match_pins_and_report(self):
        pins = pinned("Map/Pins.lua")
        self.assertRegex(pins, r'OPENMAP_PINS_SHARED = \{\n\ttext = "%s",\n\tbutton1 = L\["Add them"\],\n\tbutton2 = L\["Ignore"\],')
        self.assertRegex(pins, r'OPENMAP_PINS_CLEAR = \{\n\ttext = "%s",\n\tbutton1 = L\["Delete"\],')
        report = pinned("Map/Report.lua")
        self.assertIn('StaticPopupDialogs.OPENMAP_REPORT_NOTE = {\n\ttext = "|cffffd100" .. L["Report, step 2 of 2:"] .. "|r " '
                      '.. L["what\'s wrong?"] .. "\\n|cffaaaaaa"\n\t\t.. L["(the map, the menu, a setting ... anything: '
                      'a sentence is plenty)"] .. "|r",', report)

    def test_dungeon_heading_matches_dungeons(self):
        text = pinned("Map/Dungeons.lua")
        self.assertIn('view = CreateFrame("Frame", "OpenMapDungeonView", sc)', text)
        self.assertIn("view.side = side", text)
        self.assertIn('side.sub = Look:Font(side:CreateFontString(nil, "OVERLAY"), 12)', text)
        self.assertIn('side.sub:SetText((Range(inst) and (LEVEL or "Level") .. " " .. Range(inst) or "")', text)
        open_view = text.index("local function OpenView(inst, pin)")
        build = text.index("if not view then BuildView() end", open_view)
        inside = text.index("mod.InsideThisDungeon(inst)", open_view)
        self.assertLess(build, inside)

    def test_loaded_after_translations_and_packaged(self):
        toc = (ADDON / "AAzerothOpenMap.toc").read_text(encoding="utf-8").split()
        self.assertLess(toc.index("Translations.lua"), toc.index("LateTexts.lua"))
        catalog = (ROOT / "scripts/catalog.py").read_text(encoding="utf-8")
        self.assertIn('"LateTexts.lua"', catalog.split("PACKAGE_FILES", 1)[1].split("]", 1)[0])

    def test_never_writes_globals(self):
        code = "\n".join(line for line in SOURCE.splitlines() if not line.lstrip().startswith("--"))
        self.assertNotRegex(code, r"_G\.\w+\s*=[^=]|_G\[[^\]]+\]\s*=[^=]|^LEVEL\s*=", "writes a global")
        self.assertNotIn("setmetatable(_G", code)


MOCKS = r'''
LEVEL = "Level"
function hooksecurefunc(object, method, callback)
  local original = object[method]
  object[method] = function(...)
    local results = {original(...)}
    callback(...)
    return unpack(results)
  end
end
function FontString(text)
  return {text = text, writes = 0,
    GetText = function(self) return self.text end,
    SetText = function(self, value) self.text = value; self.writes = self.writes + 1 end,
    GetStringWidth = function(self) return #self.text * 10 end}
end
function Tab(key, english, x)
  local tab = {key = key, Text = FontString(english), point = {"BOTTOMLEFT", "menu", "TOPLEFT", x, -40}}
  tab.width = math.max(84, tab.Text:GetStringWidth() + 40)
  function tab:GetWidth() return self.width end
  function tab:SetWidth(value) self.width = value end
  function tab:GetNumPoints() return 1 end
  function tab:GetPoint() return unpack(self.point) end
  function tab:SetPoint(a, b, c, x, y) self.point = {a, b, c, x, y} end
  return tab
end
function Button(fields)
  fields.hooks = {}
  function fields:HookScript(event, callback) self.hooks[event] = callback end
  return fields
end
GameTooltip = {owner = nil, lines = 0, shows = 0}
function GameTooltip:GetName() return "GameTooltip" end
function GameTooltip:GetOwner() return self.owner end
function GameTooltip:NumLines() return self.lines end
function GameTooltip:Show() self.shows = self.shows + 1 end
function ShowTip(owner, ...)
  GameTooltip.owner, GameTooltip.lines, GameTooltip.shows = owner, select("#", ...), 0
  for i = 1, select("#", ...) do _G["GameTooltipTextLeft" .. i] = FontString((select(i, ...))) end
end
StaticPopupDialogs = {}
'''

# OpenMap's side, built as its files would: L read before our translation, so in English.
OPENMAP = r'''
local L = OpenMap.L
local mod = {}
OpenMap.modules = {worldmap = mod}
mod.TOWNSFOLK = {
  {key = "vendor", name = L["Vendors"]}, {key = "prof_firstaid", name = L["First Aid"]},
  {key = "profTrainer", name = L["Other trainers"]}, {key = "odd", name = "Not in the catalogue"},
}
StaticPopupDialogs.OPENMAP_PINS_SHARED = {text = "%s", button1 = L["Add them"], button2 = L["Ignore"]}
StaticPopupDialogs.OPENMAP_PINS_CLEAR = {text = "%s", button1 = L["Delete"], button2 = "Cancel"}
StaticPopupDialogs.OPENMAP_REPORT_NOTE = {
  text = "|cffffd100" .. L["Report, step 2 of 2:"] .. "|r " .. L["what's wrong?"] .. "\n|cffaaaaaa"
    .. L["(the map, the menu, a setting ... anything: a sentence is plenty)"] .. "|r"}
local TABS = {L["On the map"], L["Look"], L["More"]}
local TOOLS = {{"quill", L["Pen"]}, {"erase", L["Erase"]}}
function mod:SetupPanel(map)
  OpenMapMenu = {tabs = {Tab("show", SHOW_TEXT or TABS[1], 12), Tab("look", TABS[2], 154), Tab("more", TABS[3], 240)}}
end
function mod:SetupSketch(map)
  local tray = {tools = {}, inks = {}}
  for _, tool in ipairs(TOOLS) do
    tray.tools[#tray.tools + 1] = Button({key = tool[1], label = FontString(tool[2])})
  end
  tray.inks[1] = Button({})
  map.children = {{}, tray}
end
function mod.InsideThisDungeon() return false end
WorldMap = {children = {}}
function WorldMap:GetChildren() return unpack(self.children) end
'''


class LateTextsBehaviour(unittest.TestCase):
    def setUp(self):
        core = PINNED / "Core.lua"
        if not core.exists():
            self.skipTest("pinned OpenMap Core.lua missing: run python3 scripts/catalog.py fetch")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MOCKS)
        self.lua.execute('''
function CreateFrame() return {SetScript = function() end, RegisterEvent = function() end} end
C_AddOns = {GetAddOnMetadata = function() return "0.8.16" end}''')
        ns = self.lua.eval('{Client = "Forever"}')
        self.lua.execute(core.read_text(encoding="utf-8"), "OpenMap", ns)
        self.lua.execute(OPENMAP)
        for name in ("Translations.lua", "LateTexts.lua"):
            self.lua.execute((ADDON / name).read_text(encoding="utf-8"), "AAzerothOpenMap", self.lua.table())
        self.mod = self.lua.eval("OpenMap.modules.worldmap")

    def test_townsfolk_names_become_czech(self):
        names = [self.mod.TOWNSFOLK[i].name for i in range(1, 5)]
        self.assertEqual(names, [CATALOGUE["Vendors"], CATALOGUE["First Aid"], CATALOGUE["Other trainers"],
                                 "Not in the catalogue"])

    def test_popups_become_czech(self):
        dialogs = self.lua.globals().StaticPopupDialogs
        self.assertEqual(dialogs.OPENMAP_PINS_SHARED.button1, CATALOGUE["Add them"])
        self.assertEqual(dialogs.OPENMAP_PINS_SHARED.button2, CATALOGUE["Ignore"])
        self.assertEqual(dialogs.OPENMAP_PINS_CLEAR.button1, CATALOGUE["Delete"])
        self.assertEqual(dialogs.OPENMAP_PINS_CLEAR.button2, "Cancel")
        note = dialogs.OPENMAP_REPORT_NOTE.text
        self.assertIn(CATALOGUE["Report, step 2 of 2:"], note)
        self.assertIn(CATALOGUE["what's wrong?"], note)
        self.assertTrue(note.startswith("|cffffd100") and note.endswith("|r"))

    def test_menu_tabs_relabelled_and_widened_in_order(self):
        self.mod.SetupPanel(self.mod, self.lua.eval("WorldMap"))
        tabs = self.lua.eval("OpenMapMenu.tabs")
        show, look, more = tabs[1], tabs[2], tabs[3]
        self.assertEqual([t.Text.text for t in (show, look, more)],
                         [CATALOGUE["On the map"], CATALOGUE["Look"], CATALOGUE["More"]])
        # Stub width: 10 per byte. "On the map" 140 kept; "Look" 84 -> "Vzhled" 100; "More" 84 -> wider.
        self.assertEqual(show.width, 140)
        self.assertEqual(look.width, max(84, len(CATALOGUE["Look"].encode()) * 10 + 40))
        self.assertEqual(show.point[4], 12)
        self.assertEqual(look.point[4], 154)
        self.assertEqual(more.point[4], 240 + look.width - 84)

    def test_menu_tabs_leave_other_texts(self):
        self.lua.globals().SHOW_TEXT = "Another addon's text"
        self.mod.SetupPanel(self.mod, self.lua.eval("WorldMap"))
        tabs = self.lua.eval("OpenMapMenu.tabs")
        self.assertEqual(tabs[1].Text.text, "Another addon's text")
        self.assertEqual(tabs[2].Text.text, CATALOGUE["Look"])

    def test_sketch_tools_and_tooltips(self):
        world = self.lua.eval("WorldMap")
        self.mod.SetupSketch(self.mod, world)
        self.mod.SetupSketch(self.mod, world)   # (again: no second hook)
        tray = world.children[2]
        pen, erase, ink = tray.tools[1], tray.tools[2], tray.inks[1]
        self.assertEqual(pen.label.text, CATALOGUE["Pen"])
        self.assertEqual(erase.label.text, CATALOGUE["Erase"])
        show_tip = self.lua.globals().ShowTip
        tip = self.lua.globals().GameTooltip
        show_tip(pen, "Pen", "Draw freely.")
        pen.hooks.OnEnter(pen)
        g = self.lua.globals()
        self.assertEqual(g.GameTooltipTextLeft1.text, CATALOGUE["Pen"])
        self.assertEqual(g.GameTooltipTextLeft2.text, CATALOGUE["Draw freely."])
        self.assertEqual(tip.shows, 1)
        show_tip(ink, "Red")
        ink.hooks.OnEnter(ink)
        self.assertEqual(g.GameTooltipTextLeft1.text, CATALOGUE["Red"])
        # Another owner's tooltip is left alone.
        show_tip(erase, "Erase")
        pen.hooks.OnEnter(pen)
        self.assertEqual(g.GameTooltipTextLeft1.text, "Erase")
        self.assertEqual(tip.shows, 0)

    def test_dungeon_heading_level_in_czech_and_global_kept(self):
        self.lua.execute('OpenMapDungeonView = {side = {sub = FontString("Level |cff40c040 10-25|r")}}')
        self.mod.InsideThisDungeon({})
        sub = self.lua.eval("OpenMapDungeonView.side.sub")
        self.assertEqual(sub.text, "Úroveň |cff40c040 10-25|r")
        sub.SetText(sub, "Level 30-40   |cffbbbbbbRaid|r")
        self.assertEqual(sub.text, "Úroveň 30-40   |cffbbbbbbRaid|r")
        sub.SetText(sub, "")
        self.assertEqual(sub.text, "")
        self.mod.InsideThisDungeon({})          # (hooked once)
        writes = sub.writes
        sub.SetText(sub, "Level 5")
        self.assertEqual(sub.writes, writes + 2)
        self.assertEqual(self.lua.globals().LEVEL, "Level")

    def test_dungeon_heading_waits_for_the_view(self):
        self.mod.InsideThisDungeon({})          # no view yet: nothing to do, no error
        self.lua.execute('OpenMapDungeonView = {side = {sub = FontString("Level 1")}}')
        self.mod.InsideThisDungeon({})
        self.assertEqual(self.lua.eval("OpenMapDungeonView.side.sub.text"), "Úroveň 1")

    def test_inert_without_openmap(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE, "AAzerothOpenMap", lua.table())
        self.assertIsNone(lua.eval("OpenMap"))


if __name__ == "__main__":
    unittest.main()
