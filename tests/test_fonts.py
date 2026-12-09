"""Font layer regressions with WoW API stubs; these mocks do not prove WoW rendering."""
from pathlib import Path
import re
import struct
import unittest

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "addon/AAzerothOpenMap"
FONT = ADDON / "Fonts/GentiumBook-Regular.ttf"
FONT_PATH = "Interface\\AddOns\\AAzerothOpenMap\\Fonts\\GentiumBook-Regular.ttf"
PINNED_CORE = ROOT / ".cache/openmap-fa2df50540b31a25c8b4e5ae632e3edc444b2932/OpenMap/Core.lua"
CHECKOUT = PINNED_CORE.parent

MOCKS = r'''
timers = {}
combat = false
frames = {}
loaded = {}
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"
function InCombatLockdown() return combat end
C_Timer = {After = function(_, callback) table.insert(timers, callback) end}
C_AddOns = {
  GetAddOnMetadata = function() return "0.8.16" end,
  IsAddOnLoaded = function(name) return loaded[name] == true end,
}
function Flush()
  local calls = 0
  while #timers > 0 do
    calls = calls + 1
    assert(calls < 30, "Font refresh must settle without polling")
    local batch = timers; timers = {}
    for _, callback in ipairs(batch) do callback() end
  end
end
function hooksecurefunc(object, method, callback)
  if type(object) == "string" then object, method, callback = _G, object, method end
  local original = object[method]
  object[method] = function(...)
    local results = {original(...)}
    callback(...)
    return unpack(results)
  end
end
local function noop() end
-- Unknown methods (capitalised) do nothing; unknown fields stay nil.
local methods = {__index = function(_, key) if type(key) == "string" and key:match("^%u") then return noop end end}
function NewFont(path, size, flags, color)
  return setmetatable({
    path = path or "Fonts\\FRIZQT__.TTF", size = size or 12,
    flags = flags or "OUTLINE", color = color or "gold", writes = 0,
    GetFont = function(self) return self.path, self.size, self.flags end,
    SetFont = function(self, path, size, flags)
      self.path, self.size, self.flags = path, size, flags
      self.writes = self.writes + 1
      return true
    end,
    SetFontObject = function(self, font)
      self.path, self.size, self.flags = font.path, font.size, font.flags
      self.writes = self.writes + 1
    end,
    CopyFontObject = function(self, source)
      self.path, self.size, self.flags, self.color = source.path, source.size, source.flags, source.color
    end,
    IsObjectType = function(_, kind) return kind == "FontString" end,
    SetText = function(self, text) self.text = text end,
    GetText = function(self) return self.text end,
  }, methods)
end
function CreateFont(name)
  local font = NewFont()
  _G[name] = font
  return font
end
GameFontNormal = NewFont("Fonts\\FRIZQT__.TTF", 12, "", "gold")
GameFontHighlight = NewFont("Fonts\\FRIZQT__.TTF", 12, "", "white")
ChatFontNormal = NewFont("Fonts\\ARIALN.TTF", 14, "", "white")
function CreateFrame(kind, name, parent)
  local frame = setmetatable({
    kind = kind, children = {}, regions = {}, scripts = {}, events = {}, shown = true, level = 1,
    GetChildren = function(self) return unpack(self.children) end,
    GetRegions = function(self) return unpack(self.regions) end,
    GetName = function() return name end,
    GetParent = function(self) return self.parent end,
    IsObjectType = function(self, kind) return self.kind == kind end,
    IsProtected = function(self) return self.protected == true end,
    IsForbidden = function(self) return self.forbidden == true end,
    IsVisible = function(self) return self.shown end,
    IsShown = function(self) return self.shown end,
    GetFrameLevel = function(self) return self.level end,
    HookScript = function(self, event, callback)
      self.scripts[event] = self.scripts[event] or {}
      table.insert(self.scripts[event], callback)
    end,
    SetScript = function(self, event, callback) self.scripts[event] = {callback} end,
    RegisterEvent = function(self, event) self.events[event] = true end,
    CreateFontString = function(self, _, _, template)
      local font = template and _G[template]
      local region = NewFont(font and font.path, font and font.size, font and font.flags)
      table.insert(self.regions, region)
      return region
    end,
    CreateTexture = function(self) return setmetatable({IsObjectType = function() return false end},
      methods) end,
    Fire = function(self, event, ...)
      for _, callback in ipairs(self.scripts[event] or {}) do callback(self, ...) end
    end,
  }, methods)
  if name then _G[name] = frame end
  if parent then frame.parent = parent; table.insert(parent.children, frame) end
  table.insert(frames, frame)
  return frame
end
function Event(event, ...)
  for _, frame in ipairs(frames) do
    if frame.events[event] then frame:Fire("OnEvent", event, ...) end
  end
end
function Label(frame, text, path, name)
  local region = NewFont(path)
  region.text = text
  region.GetName = function() return name end
  region.GetParent = function() return frame end
  if name then _G[name] = region end
  table.insert(frame.regions, region)
  return region
end
function Button(name, parent)
  local button = CreateFrame("Button", name, parent)
  for _, state in ipairs({"Normal", "Highlight", "Disabled"}) do
    button[state] = NewFont(nil, 12, "", state)
    button["Get" .. state .. "FontObject"] = function(self) return self[state] end
    button["Set" .. state .. "FontObject"] = function(self, font) self[state] = font end
  end
  return button
end
UIParent = CreateFrame("Frame", "UIParent")
WorldMapFrame = CreateFrame("Frame", "WorldMapFrame", UIParent)
blizzardTitle = Label(WorldMapFrame, "World Map")
canvas = CreateFrame("Frame", nil, WorldMapFrame)
zoneLabel = Label(canvas, "Elwynn Forest")
GameTooltip = CreateFrame("GameTooltip", "GameTooltip", UIParent)
GameTooltip.shows = 0
function GameTooltip:GetOwner() return self.owner end
function GameTooltip:SetOwner(owner) self.owner = owner end
function GameTooltip:AddLine(text)
  self.lines = (rawget(self, "lines") or 0) + 1
  local line = rawget(self, "Line" .. self.lines)
    or Label(self, "", nil, self:GetName() .. "TextLeft" .. self.lines)
  self["Line" .. self.lines] = line
  line:SetText(text)
end
function GameTooltip:Show()
  self.shows = self.shows + 1
  assert(self.shows < 50, "Tooltip reflow must not recurse")
end
function GameTooltip:Hide() self.lines = 0; self:Fire("OnHide") end
Settings = {RegisterCanvasLayoutCategory = function(frame, name) return {frame = frame, name = name} end}
'''

OPENMAP_STUB = r'''
local ns = {Client = "Forever", L = setmetatable({}, {__index = function(_, k) return k end})}
_G.OpenMap = ns
ns.Look = {}
function ns.Look:Font(fs, size, flags) fs:SetFont(STANDARD_TEXT_FONT, size or 12, flags or "") return fs end
function ns.Look:Panel(frame) return frame end
function ns.Look:Window(frame, title)
  local text = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  text:SetText(title)
  return 21, text
end
function ns.Look:Dropdown(frame) return 6, 6, 6, 6 end
'''

MODULE = r'''
local ns = _G.OpenMap
sets = {}
ns.MapStitch = {PinSets = function() return sets end}
ns.modules = ns.modules or {}
mod = {padRoots = {}}
ns.modules.worldmap = mod
function mod.CreateSearch(parent, width)
  local box = CreateFrame("EditBox", nil, parent)
  box.path, box.size, box.flags, box.writes = "Fonts\\ARIALN.TTF", 14, "", 0
  box.GetFont = function(self) return self.path, self.size, self.flags end
  box.SetFont = function(self, p, s, f) self.path, self.size, self.flags = p, s, f; self.writes = self.writes + 1; return true end
  searchBox = box
  return box
end
function mod:RefreshPanel() return "panel" end
function mod.RefreshPins() return "pins" end
function mod.InsideThisDungeon(inst) return false end
'''


class FontTests(unittest.TestCase):
    real_core = False

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MOCKS)
        if self.real_core:
            if not PINNED_CORE.exists():
                self.skipTest("pinned OpenMap Core.lua missing: run python3 scripts/catalog.py fetch")
            ns = self.lua.eval('{Client = "Forever"}')
            self.lua.execute(PINNED_CORE.read_text(encoding="utf-8"), "OpenMap", ns)
        else:
            self.lua.execute(OPENMAP_STUB)
        self.lua.execute(MODULE)
        self.lua.execute((ADDON / "Fonts.lua").read_text(encoding="utf-8"), "AAzerothOpenMap", self.lua.table())

    def run_lua(self, text):
        self.lua.execute(text)

    def path(self, expression):
        return self.lua.eval(expression + ".path")

    def assert_font(self, expression, path=FONT_PATH):
        self.assertEqual(self.path(expression), path, expression)

    def login(self):
        self.run_lua('Event("PLAYER_LOGIN"); Flush()')


class OwnedFramesTests(FontTests):
    def test_named_pad_root_and_look_frames_only_keep_size_flags_and_skip_protected(self):
        self.run_lua('''
          menu = CreateFrame("Frame", "OpenMapMenu", WorldMapFrame)
          title = Label(menu, "Nastavení mapy"); title.size, title.flags = 14, ""
          row = CreateFrame("Frame", nil, menu)
          rowText = Label(row, "Ukázat úkoly")
          protected = CreateFrame("Frame", nil, menu); protected.protected = true
          protectedText = Label(protected, "Chráněné")
          forbidden = CreateFrame("Frame", nil, menu); forbidden.forbidden = true
          forbiddenText = Label(forbidden, "Zakázané")
          rail = CreateFrame("Frame", nil, WorldMapFrame)
          railText = Label(rail, "Oblíbené")
          table.insert(mod.padRoots, rail)
          Event("PLAYER_LOGIN"); Flush()
          editor = CreateFrame("Frame", nil, WorldMapFrame)
          editorText = Label(editor, "Poznámka na mapě")
          OpenMap.Look:Window(editor, "Špendlík")
          Flush()
        ''')
        for name in ("title", "rowText", "railText", "editorText", "editor.regions[2]"):
            self.assert_font(name)
        self.assertEqual(self.lua.eval("title.size"), 14)
        self.assertEqual(self.lua.eval("title.flags"), "")
        self.assertEqual(self.lua.eval("title.color"), "gold")
        for name in ("blizzardTitle", "zoneLabel", "protectedText", "forbiddenText"):
            self.assertEqual(self.lua.eval(name + ".writes"), 0, name)
        for name in ("GameFontNormal", "GameFontHighlight", "ChatFontNormal"):
            self.assertEqual(self.lua.eval(name + ".writes"), 0, name)

    def test_button_states_get_private_copies_with_their_colours(self):
        self.run_lua('''
          menu = CreateFrame("Frame", "OpenMapMenu")
          button = Button(nil, menu)
          shared = button.Normal
          outside = Button("UnrelatedButton"); outside.Normal = shared
          Event("PLAYER_LOGIN"); Flush()
          menu:Fire("OnShow"); Flush()
        ''')
        for state in ("Normal", "Highlight", "Disabled"):
            self.assert_font("button." + state)
            self.assertEqual(self.lua.eval("button." + state + ".color"), state)
        self.assertEqual(self.lua.eval("shared.writes"), 0)
        self.assertEqual(self.lua.eval("outside.Normal == shared"), True)
        self.assertEqual(self.lua.eval("#menu.scripts.OnShow"), 1)

    def test_glyphless_detection_ignores_case_and_slashes_and_leaves_other_faces(self):
        self.run_lua('''
          box = CreateFrame("Frame", "OpenMapBench")
          a = Label(box, "a", "fonts/arialn.ttf")
          b = Label(box, "b", "Fonts\\\\MORPHEUS.TTF")
          c = Label(box, "c", "Interface\\\\AddOns\\\\Other\\\\Face.ttf")
          Event("PLAYER_LOGIN"); Flush()
        ''')
        self.assert_font("a")
        self.assert_font("b")
        self.assertEqual(self.lua.eval("c.writes"), 0)

    def test_dungeon_map_content_is_not_walked_or_hooked(self):
        self.run_lua('''
          view = CreateFrame("Frame", "OpenMapDungeonView")
          viewTitle = Label(view, "Žalář")
          view.port = CreateFrame("Frame", nil, view)
          view.page = CreateFrame("Frame", nil, view.port)
          pin = CreateFrame("Button", nil, view.page)
          pinText = Label(pin, "Boss")
          Event("PLAYER_LOGIN"); Flush()
        ''')
        self.assert_font("viewTitle")
        self.assertEqual(self.lua.eval("pinText.writes"), 0)
        self.assertEqual(self.lua.eval("pin.scripts.OnShow == nil"), True)

    def test_dungeon_view_built_while_the_map_is_open_is_found(self):
        self.run_lua('''
          Event("PLAYER_LOGIN"); WorldMapFrame:Fire("OnShow"); Flush()
          -- OpenView builds the view on the first dungeon opened, the map already shown
          view = CreateFrame("Frame", "OpenMapDungeonView", WorldMapFrame)
          bar = CreateFrame("Frame", nil, view)
          back = Button(nil, bar)
          table.insert(mod.padRoots, view)
          assert(mod.InsideThisDungeon({1}) == false); Flush()
          -- later opens find nothing new and add no second hook
          mod.InsideThisDungeon({1}); Flush()
        ''')
        self.assert_font("back.Normal")
        self.assertEqual(self.lua.eval("#view.scripts.OnShow"), 1)

    def test_late_roots_rows_search_and_settings_page(self):
        self.run_lua('''
          Event("PLAYER_LOGIN"); Flush()
          -- a root OpenMap lists later, found when the map opens
          favBar = CreateFrame("Frame", nil, WorldMapFrame)
          favText = Label(favBar, "Najdi mě")
          table.insert(mod.padRoots, favBar)
          WorldMapFrame:Fire("OnShow"); Flush()
          -- a row added to an open window, then its content refreshed
          newRow = CreateFrame("Frame", nil, favBar)
          rowText = Label(newRow, "Přidat špendlík")
          assert(mod:RefreshPanel() == "panel"); Flush()
          -- the title-bar search
          holder = CreateFrame("Frame", nil, WorldMapFrame)
          mod.CreateSearch(holder, 190); Flush()
          -- Blizzard's settings page, only OpenMap's
          panel = CreateFrame("Frame")
          panelButton = Button(nil, panel)
          Settings.RegisterCanvasLayoutCategory(panel, "OpenMap")
          other = CreateFrame("Frame"); otherText = Label(other, "Other")
          Settings.RegisterCanvasLayoutCategory(other, "SomethingElse")
          Flush()
        ''')
        self.assert_font("favText")
        self.assert_font("rowText")
        self.assert_font("searchBox")
        self.assertEqual(self.lua.eval("searchBox.size"), 14)
        self.assert_font("panelButton.Normal")
        self.assertEqual(self.lua.eval("otherText.writes"), 0)
        self.assertEqual(self.lua.eval("blizzardTitle.writes"), 0)

    def test_combat_defers_and_refreshes_coalesce_without_accumulating(self):
        self.run_lua('''
          menu = CreateFrame("Frame", "OpenMapMenu")
          label = Label(menu, "Příští")
          combat = true
          Event("PLAYER_LOGIN"); Flush()
          assert(label.writes == 0)
          combat = false; Event("PLAYER_REGEN_ENABLED"); Flush()
          for i = 1, 10 do menu:Fire("OnShow") end
          assert(#timers == 1); Flush()
        ''')
        self.assert_font("label")
        self.assertEqual(self.lua.eval("label.size"), 12)
        self.assertEqual(self.lua.eval("label.writes"), 1)

    def test_main_addon_global_fonts_step_aside_and_share_its_face(self):
        self.run_lua('''
          main = "Interface\\\\AddOns\\\\AzerothCesky\\\\Fonts\\\\Face.ttf"
          loaded.AzerothCesky = true
          for _, font in ipairs({GameFontNormal, GameFontHighlight}) do font.path = main end
          menu = CreateFrame("Frame", "OpenMapMenu")
          viaObject = menu:CreateFontString(nil, "OVERLAY", "GameFontNormal")
          button = Button(nil, menu)
          for _, state in ipairs({"Normal", "Highlight", "Disabled"}) do button[state].path = main end
          direct = OpenMap.Look:Font(menu:CreateFontString(nil, "OVERLAY"), 13, "OUTLINE")
          before = direct.writes
          Event("PLAYER_LOGIN"); Flush()
        ''')
        self.assertEqual(self.lua.eval("viaObject.writes"), 0)
        self.assertEqual(self.lua.eval("button.Normal.writes"), 0)
        self.assertEqual(self.lua.eval("AAzerothOpenMapFont1"), None)
        main = self.lua.eval("main")
        self.assert_font("direct", main)
        self.assertEqual(self.lua.eval("direct.size"), 13)
        self.assertEqual(self.lua.eval("direct.flags"), "OUTLINE")

    def test_without_the_main_addon_its_lookalike_face_is_not_trusted(self):
        self.run_lua('''
          GameFontNormal.path = "Interface\\\\AddOns\\\\SomeUI\\\\Face.ttf"
          menu = CreateFrame("Frame", "OpenMapMenu")
          direct = OpenMap.Look:Font(menu:CreateFontString(nil, "OVERLAY"), 13)
          Event("PLAYER_LOGIN"); Flush()
        ''')
        self.assert_font("direct")


class RealCoreLookTests(FontTests):
    real_core = True

    def test_real_look_helpers_route_openmaps_own_frames_and_texts(self):
        self.run_lua('''
          Event("PLAYER_LOGIN"); Flush()
          local Look = OpenMap.Look
          caption = Look:Font(canvas:CreateFontString(nil, "OVERLAY", "GameFontNormal"), 13, "OUTLINE")
          window = CreateFrame("Frame", "OpenMapReport", UIParent)
          top, title = Look:Window(window, "Nahlásit problém")
          list = CreateFrame("Frame", nil, WorldMapFrame)
          Look:Dropdown(list)
          row = CreateFrame("Button", nil, list)
          rowText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
          bar = CreateFrame("Frame", nil, WorldMapFrame)
          Look:Panel(bar, {alpha = 0.9})
          barText = Label(bar, "Kreslení")
          Flush()
        ''')
        for name in ("caption", "title", "rowText", "barText"):
            self.assert_font(name)
        self.assertEqual(self.lua.eval("caption.size"), 13)
        self.assertEqual(self.lua.eval("caption.flags"), "OUTLINE")
        self.assertEqual(self.lua.eval("zoneLabel.writes"), 0)
        self.assertEqual(self.lua.eval("blizzardTitle.writes"), 0)


class TooltipTests(FontTests):
    def setUp(self):
        super().setUp()
        self.run_lua('''
          menu = CreateFrame("Frame", "OpenMapMenu", WorldMapFrame)
          tile = CreateFrame("Button", nil, menu)
          pinRoot = CreateFrame("Frame", nil, canvas)
          sets.notes = {frame = CreateFrame("Frame", nil, pinRoot)}
          pin = CreateFrame("Button", nil, sets.notes.frame)
          foreign = CreateFrame("Frame", "AnotherAddon")
          blizzardButton = CreateFrame("Button", nil, WorldMapFrame)
          Event("PLAYER_LOGIN"); Flush()
          function Tip(owner, text)
            GameTooltip:SetOwner(owner); GameTooltip:AddLine(text); GameTooltip:Show()
          end
        ''')

    def test_reused_shared_lines_keep_native_font_without_core_methods(self):
        self.run_lua('''
          Label(GameTooltip, "Úroveň", nil, "GameTooltipTextRight1")
          for i = 1, 20 do
            if i == 11 then AzerothCeskyAPI = {GetInterface = function() return {} end} end
            Tip(tile, "Najdi mě")
            GameTooltip:Hide()
          end
        ''')
        for name in ("GameTooltipTextLeft1", "GameTooltipTextRight1"):
            self.assertEqual(self.lua.eval(name + ".writes"), 0, name)
            self.assert_font(name, "Fonts\\FRIZQT__.TTF")

    def test_shared_lines_delegate_menu_and_pin_apply_and_restore_to_core(self):
        self.run_lua('''
          local applies, restores = {}, {}
          local core = {
            ApplyTooltipFont = function(region, text)
              applies[#applies + 1] = {region, text}
              -- Simulate a core write separately from the companion's setter counters.
              region.path = "Core.ttf"
              return {kind = "applied"}
            end,
            RestoreTooltipFont = function(region)
              restores[#restores + 1] = {region, combat}
              if combat then return false, "combat" end
              region.path = STANDARD_TEXT_FONT
              return true
            end,
          }
          AzerothCeskyAPI = {GetInterface = function(version, ...)
            assert(version == 1 and select("#", ...) == 0)
            return core
          end}
          local otherFace = Label(GameTooltip, "Řádek", "Other.ttf", "GameTooltipTextRight1")
          Tip(tile, "Najdi mě")
          local line = GameTooltipTextLeft1
          assert(#applies == 1 and applies[1][1] == line and applies[1][2] == "Najdi mě")
          assert(line.path == "Core.ttf" and GameTooltip.shows == 2)
          GameTooltip:Show()
          assert(GameTooltip.shows == 3 and #applies == 1)
          GameTooltip:SetOwner(foreign)
          assert(#restores == 1 and restores[1][1] == line and line.path == STANDARD_TEXT_FONT)
          GameTooltip:Hide()
          Tip(pin, "Vzducholoď")
          assert(#applies == 2 and applies[2][1] == line and applies[2][2] == "Vzducholoď")
          GameTooltip:Hide()
          assert(#restores == 2 and restores[2][1] == line and line.path == STANDARD_TEXT_FONT)
          Tip(pin, "Vzducholoď")
          combat = true
          GameTooltip:Show()
          GameTooltip:Hide()
          assert(#applies == 3 and #restores == 3 and restores[3][1] == line and restores[3][2] == true)
          assert(line.writes == 0 and otherFace.writes == 0)
        ''')

    def test_invalid_core_interfaces_leave_shared_lines_alone(self):
        self.run_lua('''
          for _, api in ipairs({
            false,
            {GetInterface = true},
            {GetInterface = function() error("unavailable") end},
            {GetInterface = function() return true end},
            {GetInterface = function() return {ApplyTooltipFont = true} end},
          }) do
            AzerothCeskyAPI = api
            Tip(tile, "Najdi mě")
            GameTooltip:Hide()
          end
          assert(GameTooltipTextLeft1.writes == 0)
        ''')

    def test_queued_font_pass_cannot_write_any_shared_tooltip_line(self):
        self.run_lua('''
          for _, name in ipairs({"GameTooltip", "ShoppingTooltip1", "ShoppingTooltip2", "ItemRefTooltip"}) do
            local tip = _G[name] or CreateFrame("GameTooltip", name, UIParent)
            for _, side in ipairs({"Left", "Right"}) do
              local line = Label(tip, "Předmět", nil, name .. "Text" .. side .. "1")
              OpenMap.Look:Font(line)
              local hostWrites = line.writes
              Flush()
              assert(line.writes == hostWrites, name .. " " .. side)
            end
          end
        ''')

    def test_non_shared_region_keeps_existing_apply_and_restore_behavior(self):
        self.run_lua('''
          decoration = Label(GameTooltip, "Popisek", nil, "GameTooltipCaption")
          Tip(tile, "Najdi mě")
          assert(decoration.path ~= STANDARD_TEXT_FONT)
          GameTooltip:SetOwner(foreign)
          assert(decoration.path == STANDARD_TEXT_FONT)
          GameTooltip:Show()
          GameTooltip:Hide()
          Tip(blizzardButton, "World map")
          assert(decoration.writes == 2)
        ''')
        self.assert_font("decoration", "Fonts\\FRIZQT__.TTF")

    def test_combat_restores_and_does_not_apply(self):
        self.run_lua('''
          decoration = Label(GameTooltip, "Popisek")
          Tip(tile, "Najdi mě")
          combat = true
          GameTooltip:Hide()
          Tip(tile, "Najdi mě")
        ''')
        self.assert_font("decoration", "Fonts\\FRIZQT__.TTF")
        self.assertEqual(self.lua.eval("decoration.writes"), 2)

    def test_restoration_keeps_another_addons_newer_font(self):
        self.run_lua('''
          decoration = Label(GameTooltip, "Popisek")
          Tip(tile, "Najdi mě")
          decoration:SetFont("OtherAddon.ttf", 15, "")
          GameTooltip:Hide()
        ''')
        self.assert_font("decoration", "OtherAddon.ttf")


class AceOptionsTests(FontTests):
    def setUp(self):
        super().setUp()
        self.run_lua('''
          gui = {Release = function(self, widget)
            for _, child in ipairs(widget.children or {}) do self:Release(child) end
            widget.frame.parent = UIParent
          end}
          tooltip = CreateFrame("GameTooltip", "AceConfigDialogTooltip", UIParent)
          tooltip.shows = 0
          tooltip.GetOwner, tooltip.SetOwner = GameTooltip.GetOwner, GameTooltip.SetOwner
          tooltip.AddLine, tooltip.Show, tooltip.Hide = GameTooltip.AddLine, GameTooltip.Show, GameTooltip.Hide
          dialog = {OpenFrames = {}, tooltip = tooltip, FeedGroup = function() end}
          function LibStub(name) return name == "AceGUI-3.0" and gui or dialog end
          function Widget(parent)
            local frame = CreateFrame("Frame", nil, parent and parent.frame)
            local widget = {frame = frame, children = {}}
            frame.obj = widget
            if parent then table.insert(parent.children, widget) end
            return widget
          end
          window = Widget()
          windowTitle = Label(window.frame, "OpenMap")
          check = Widget(window)
          checkText = Label(check.frame, "Ukázat úkoly")
          dropdown = Widget(window)
          dropdown.pullout = Widget()
          item = Label(dropdown.pullout.frame, "Tmavé")
          Event("PLAYER_LOGIN"); Flush()
        ''')

    def test_openmaps_options_window_changes_and_restores_on_release(self):
        self.run_lua('''
          dialog.OpenFrames.OpenMap = window
          dialog:FeedGroup("OpenMap"); Flush()
        ''')
        for name in ("windowTitle", "checkText", "item"):
            self.assert_font(name)
        self.assertEqual(self.lua.eval("window.frame.scripts.OnShow == nil"), True)
        self.run_lua('''
          tooltip:SetOwner(check.frame); tooltip:AddLine("Popis"); tooltip:Show()
          assert(tooltip.Line1.path ~= "Fonts\\\\FRIZQT__.TTF")
          tooltip:Hide()
          gui:Release(check); gui:Release(dropdown.pullout)
        ''')
        self.assertEqual(self.path("checkText"), "Fonts\\FRIZQT__.TTF")
        self.assertEqual(self.path("item"), "Fonts\\FRIZQT__.TTF")
        self.assertEqual(self.path("tooltip.Line1"), "Fonts\\FRIZQT__.TTF")
        self.assert_font("windowTitle")
        self.run_lua("gui:Release(window)")
        self.assertEqual(self.path("windowTitle"), "Fonts\\FRIZQT__.TTF")

    def test_other_addons_options_are_untouched(self):
        self.run_lua('''
          dialog.OpenFrames.Other = window
          dialog:FeedGroup("Other"); Flush()
          tooltip:SetOwner(check.frame); tooltip:AddLine("Other"); tooltip:Show()
        ''')
        self.assertEqual(self.lua.eval("checkText.writes"), 0)
        self.assertEqual(self.lua.eval("tooltip.Line1.writes"), 0)


class SurveyTests(unittest.TestCase):
    def test_named_list_covers_openmaps_named_frames(self):
        if not CHECKOUT.exists():
            self.skipTest("pinned OpenMap files missing: run python3 scripts/catalog.py fetch")
        names = set()
        for path in list(CHECKOUT.glob("*.lua")) + list((CHECKOUT / "Map").glob("*.lua")):
            names.update(re.findall(r'CreateFrame\("\w+",\s*"(OpenMap\w*)"', path.read_text(encoding="utf-8")))
        listed = set(re.findall(r'"(OpenMap\w+)"', (ADDON / "Fonts.lua").read_text(encoding="utf-8")
                                .split("local NAMED = {", 1)[1].split("}", 1)[0]))
        self.assertTrue(names)
        self.assertEqual(names, listed)


class FontAssetTests(unittest.TestCase):
    def test_bundled_font_contains_czech_glyphs(self):
        # Read the font's Unicode BMP cmap (format 4), not its name/filename.
        data = FONT.read_bytes()
        u16 = lambda offset: struct.unpack_from(">H", data, offset)[0]
        u32 = lambda offset: struct.unpack_from(">I", data, offset)[0]
        tables = {data[pos:pos + 4]: u32(pos + 8) for pos in range(12, 12 + u16(4) * 16, 16)}
        cmap = tables[b"cmap"]
        offsets = [cmap + u32(pos + 4)
                   for pos in range(cmap + 4, cmap + 4 + u16(cmap + 2) * 8, 8)
                   if u16(pos) == 0 or (u16(pos) == 3 and u16(pos + 2) == 1)]
        table = next(offset for offset in offsets if u16(offset) == 4)
        count = u16(table + 6) // 2
        ends = table + 14
        starts = ends + count * 2 + 2
        deltas = starts + count * 2
        ranges = deltas + count * 2
        for char in "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ„“–":
            code = ord(char)
            index = next(i for i in range(count) if u16(starts + i * 2) <= code <= u16(ends + i * 2))
            delta = u16(deltas + index * 2)
            location = ranges + index * 2
            offset = u16(location)
            glyph = u16(location + offset + (code - u16(starts + index * 2)) * 2) if offset else code
            glyph = (glyph + delta) % 65536 if glyph else 0
            self.assertNotEqual(glyph, 0, char)
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", (FONT.parent / "OFL.txt").read_text())


del FontTests

if __name__ == "__main__":
    unittest.main()
