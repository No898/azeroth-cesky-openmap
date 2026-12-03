-- Texts OpenMap reads from OpenMap.L while its own files load, before this addon has filled the
-- table, and keeps in its own tables. Their English is put right afterwards, without changing
-- OpenMap's code or any of the game's globals:
--   * tables OpenMap publishes (the townsfolk kinds, its StaticPopupDialogs entries): their
--     English texts swapped for the catalogue's Czech once, right now, before any of it is shown;
--   * frames built later from local tables (the menu's tabs, the drawing tools and inks, the
--     dungeon panel's "Level" heading): relabelled by post-hooks on OpenMap's public setup
--     functions, by their stable keys, and only while they still show OpenMap's own English.
-- Every change is a post-hook or a field of OpenMap's own (insecure) objects; Blizzard's frames,
-- Font objects and global strings (LEVEL included) are never written.
local OpenMap = _G.OpenMap
if type(OpenMap) ~= "table" or type(OpenMap.L) ~= "table" then return end
local L = OpenMap.L

-- The game's own word in the dungeon heading (OpenMap writes LEVEL .. " " .. range). The global
-- stays as it is: Blizzard's code reads it too.
local LEVEL_CS = "Úroveň"

-- The menu's checklist tabs by key (Map/Panel.lua TABS).
local TABS = {show = "On the map", look = "Look", more = "More"}
-- The drawing tools by key (Map/Sketch.lua TOOLS): {name, tooltip}.
local TOOLS = {
  quill = {"Pen", "Draw freely."},
  line = {"Line", "A straight line: drag from one end to the other."},
  arrow = {"Arrow", "An arrow: drag from its tail to where it points."},
  ring = {"Circle", "A circle: drag from its middle out."},
  mark = {"Mark", "A raid mark: click to set it down. Right-click this button for another mark."},
  erase = {"Erase", "Click a drawing to take it off."},
}
-- OpenMap's dialogs (Map/Pins.lua, Map/Report.lua): fields holding one catalogue text.
local POPUPS = {
  OPENMAP_PINS_SHARED = {button1 = "Add them", button2 = "Ignore"},
  OPENMAP_PINS_CLEAR = {button1 = "Delete"},
}
local REPORT_NOTE = "OPENMAP_REPORT_NOTE"

local function Czech(english)
  local czech = type(english) == "string" and rawget(L, english)
  return type(czech) == "string" and czech or nil
end

local function Usable(object)
  return type(object) == "table" and not (object.IsForbidden and object:IsForbidden())
end

local function Module()
  local modules = rawget(OpenMap, "modules")
  return type(modules) == "table" and type(modules.worldmap) == "table" and modules.worldmap or nil
end

local function HookIn(object, method, callback)
  if type(object) == "table" and type(object[method]) == "function" then
    hooksecurefunc(object, method, callback)
  end
end

-- Townsfolk kinds (Map/Townsfolk.lua mod.TOWNSFOLK): the menu's rows, the place search and the
-- pins' tooltips all read kind.name when they show it.
local function Townsfolk(mod)
  if type(mod.TOWNSFOLK) ~= "table" then return end
  for _, kind in ipairs(mod.TOWNSFOLK) do
    if type(kind) == "table" then
      local czech = Czech(kind.name)
      if czech then kind.name = czech end
    end
  end
end

local function ReportNote(text)
  return "|cffffd100" .. text("Report, step 2 of 2:") .. "|r " .. text("what's wrong?") .. "\n|cffaaaaaa"
    .. text("(the map, the menu, a setting ... anything: a sentence is plenty)") .. "|r"
end

local function Popups()
  local dialogs = _G.StaticPopupDialogs
  if type(dialogs) ~= "table" then return end
  for name, fields in pairs(POPUPS) do
    local dialog = dialogs[name]
    if type(dialog) == "table" then
      for field, english in pairs(fields) do
        if dialog[field] == english and Czech(english) then dialog[field] = Czech(english) end
      end
    end
  end
  local note = dialogs[REPORT_NOTE]
  if type(note) == "table" and note.text == ReportNote(function(english) return english end) then
    note.text = ReportNote(function(english) return Czech(english) or english end)
  end
end

-- The tooltip a hooked button has just shown: lines that are exactly a catalogue text.
local function TranslateTooltip(owner)
  local tip = _G.GameTooltip
  if not Usable(tip) or not tip.GetOwner or tip:GetOwner() ~= owner then return end
  local name, changed = tip:GetName(), false
  for i = 1, tip:NumLines() do
    local line = name and _G[name .. "TextLeft" .. i]
    local czech = Usable(line) and Czech(line:GetText())
    if czech then
      line:SetText(czech)
      changed = true
    end
  end
  if changed then tip:Show() end   -- (measured again for the new lines)
end

local tooltipHooked = setmetatable({}, {__mode = "k"})
local function HookTooltip(button)
  if Usable(button) and button.HookScript and not tooltipHooked[button] then
    tooltipHooked[button] = true
    button:HookScript("OnEnter", TranslateTooltip)
  end
end

-- The menu's tabs (OpenMapMenu.tabs, built in SetupPanel). A wider label widens its tab and moves
-- the tabs after it, as OpenMap sized them: max(84, text + 40).
local function MenuTabs()
  local menu = _G.OpenMapMenu
  if not Usable(menu) or type(menu.tabs) ~= "table" then return end
  local shift = 0
  for _, tab in ipairs(menu.tabs) do
    if Usable(tab) then
      if shift ~= 0 and tab.GetPoint and tab:GetNumPoints() == 1 then
        local point, relative, relativePoint, x, y = tab:GetPoint(1)
        tab:SetPoint(point, relative, relativePoint, (x or 0) + shift, y or 0)
      end
      local english = TABS[tab.key]
      local czech = Czech(english)
      local label = tab.Text
      if czech and Usable(label) and label.GetText and label:GetText() == english then
        label:SetText(czech)
        local old = tab:GetWidth()
        local width = math.max(84, label:GetStringWidth() + 40)
        if width > old then
          tab:SetWidth(width)
          shift = shift + width - old
        end
      elseif czech and tab.GetText and tab:GetText() == english then
        tab:SetText(czech)   -- (the fallback button, its size fixed)
      end
    end
  end
end

-- The drawing tray (Sketch.lua CreateTray): a child of the map with .tools and .inks.
local trays = setmetatable({}, {__mode = "k"})
local function Tray(tray)
  for _, button in ipairs(tray.tools) do
    local tool = Usable(button) and TOOLS[button.key]
    if tool then
      local czech, label = Czech(tool[1]), button.label
      if czech and Usable(label) and label:GetText() == tool[1] then label:SetText(czech) end
      HookTooltip(button)
    end
  end
  for _, button in ipairs(tray.inks) do HookTooltip(button) end
  trays[tray] = true
end

local function Trays(_, map)
  if not Usable(map) or not map.GetChildren then return end
  for _, child in ipairs({map:GetChildren()}) do
    if Usable(child) and not trays[child] and type(child.tools) == "table" and type(child.inks) == "table" then
      Tray(child)
    end
  end
end

-- The dungeon panel's heading (OpenMapDungeonView.side.sub): LEVEL .. " " .. its range, then the
-- raid mark from OpenMap.L. Built when the first dungeon map opens; OpenView then asks
-- mod.InsideThisDungeon, so that is where the heading is found.
local heading
local function FixHeading()
  local text = heading and heading:GetText()
  local level = type(_G.LEVEL) == "string" and _G.LEVEL or "Level"
  local prefix = level .. " "
  if type(text) == "string" and level ~= LEVEL_CS and text:sub(1, #prefix) == prefix then
    heading:SetText(LEVEL_CS .. " " .. text:sub(#prefix + 1))   -- (no longer the prefix: no loop)
  end
end

local function DungeonHeading()
  if heading then return end
  local view = _G.OpenMapDungeonView
  local side = Usable(view) and view.side
  local sub = Usable(side) and side.sub
  if not Usable(sub) or type(sub.SetText) ~= "function" then return end
  heading = sub
  hooksecurefunc(sub, "SetText", FixHeading)
  FixHeading()
end

local mod = Module()
if mod then
  Townsfolk(mod)
  HookIn(mod, "SetupPanel", MenuTabs)
  HookIn(mod, "SetupSketch", Trays)
  HookIn(mod, "InsideThisDungeon", DungeonHeading)
end
Popups()
