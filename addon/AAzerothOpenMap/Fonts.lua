-- Czech glyphs for OpenMap's own windows, controls and tooltips. The client's fonts (FRIZQT__,
-- ARIALN, MORPHEUS, skurri) have no ě ř ů č ň ...: a region that uses one of them gets the same
-- size and flags in a face that has them. Shared Font objects (GameFont*, ChatFontNormal ...) and
-- Blizzard's frames are never changed; buttons get private copies of their state fonts.
--
-- Which frames are OpenMap's:
--   * its named windows (NAMED below);
--   * the roots it lists itself for the gamepad cursor (worldmap module's padRoots: the rail, the
--     menu, the favourites, the pin and note editors, the dungeon view ...);
--   * every frame it dresses through its public look helpers ns.Look:Window/Panel/Dropdown (the
--     restyle point Core.lua offers other addons) and the search it builds with mod.CreateSearch;
--   * the Blizzard Settings page it registers under the name "OpenMap".
-- Every text OpenMap styles directly goes through ns.Look:Font (Core.lua: "every font goes through
-- ns.Look:Font"); those regions, map captions included, are its own texts. The client's zone and
-- place labels (Stitch.lua sets their font itself) and the map canvas are never walked.
--
-- The main addon AzerothCesky replaces every global Font object that uses a client font
-- (Core/GlobalFonts.lua, once at login). Then texts drawn through font objects already have the
-- glyphs and this layer finds nothing to do for them: it only ever changes a region whose current
-- file is a glyph-less client font. Regions OpenMap styles directly (SetFont(STANDARD_TEXT_FONT),
-- MORPHEUS) still need a face; they take the main addon's (read back from GameFontNormal), so one
-- window does not mix two faces. All work runs a frame after its trigger, after every addon's
-- PLAYER_LOGIN handler, so the main addon has made its choice by then.
--
-- The core alone writes the pooled lines of shared tooltips, through its optional tooltip API.
-- Known limitation: OpenMap's chat messages (ns:Print) use the shared chat font; left as is.
local OpenMap = _G.OpenMap
if type(OpenMap) ~= "table" then return end

local BUNDLED = "Interface\\AddOns\\AAzerothOpenMap\\Fonts\\GentiumBook-Regular.ttf"
local GLYPHLESS = {
  ["frizqt__.ttf"] = true, ["frizqt___cyr.ttf"] = true, ["arialn.ttf"] = true,
  ["morpheus.ttf"] = true, ["morpheus_cyr.ttf"] = true, ["skurri.ttf"] = true, ["skurri_cyr.ttf"] = true,
}
local SHARED_TOOLTIPS = {GameTooltip = true, ShoppingTooltip1 = true, ShoppingTooltip2 = true, ItemRefTooltip = true}
-- OpenMap's named windows (a test checks this list against OpenMap's CreateFrame calls).
local NAMED = {
  "OpenMapMenu", "OpenMapReport", "OpenMapPins", "OpenMapPinsCode", "OpenMapPinEditor",
  "OpenMapNotesExport", "OpenMapNoteEditor", "OpenMapNews", "OpenMapMinimapButton",
  "OpenMapDungeonView", "OpenMapDungeonChooser", "OpenMapBench",
}

local weak = {__mode = "k"}
local roots = setmetatable({}, weak)       -- OpenMap's root frames found so far
local watched = setmetatable({}, weak)     -- frames with our OnShow hook
local owned = setmetatable({}, weak)       -- OpenMap frames walked: owners of its GameTooltips
local pinFrames = setmetatable({}, weak)   -- the map's pin layers: owners of pin tooltips, never walked
local copies = setmetatable({}, weak)      -- shared font object -> our private copy
local ace = {regions = setmetatable({}, weak), buttons = setmetatable({}, weak)}
local pending, pendingRegions = {}, {}
local fontCount = 0
local scheduled, discoverPending, acePending = false, false, false
local Schedule, Queue

local function Glyphless(path)
  if type(path) ~= "string" then return false end
  local file = path:gsub("/", "\\"):lower():match("([^\\]+)$")
  return GLYPHLESS[file or ""] == true
end

local function Loaded(name)
  local check = (C_AddOns and C_AddOns.IsAddOnLoaded) or IsAddOnLoaded
  return check and check(name) and true or false
end

-- The face to write: the main addon's when it has replaced the game's font objects, else ours.
local function Face()
  if Loaded("AzerothCesky") and GameFontNormal and GameFontNormal.GetFont then
    local path = GameFontNormal:GetFont()
    if type(path) == "string" and path ~= "" and not Glyphless(path) then return path end
  end
  return BUNDLED
end

local function CanChange(object)
  return type(object) == "table" and not (object.IsForbidden and object:IsForbidden())
    and not (object.IsProtected and object:IsProtected())
end

local function IsType(object, kind)
  return object.IsObjectType and object:IsObjectType(kind) or false
end

local function SameFont(a, b)
  return a[1] == b[1] and a[2] == b[2] and a[3] == b[3]
end

local function SharedTooltipLine(region)
  if type(region.GetName) ~= "function" or type(region.GetParent) ~= "function" then return false end
  local name = region:GetName()
  if type(name) ~= "string" then return false end
  local tooltip = name:match("^(%w+)TextLeft%d+$") or name:match("^(%w+)TextRight%d+$")
  return SHARED_TOOLTIPS[tooltip] and _G[tooltip] ~= nil and region:GetParent() == _G[tooltip]
end

-- A region on a glyph-less client font takes `face` at its size and flags. `store` (optional)
-- remembers the original for a later Restore. Pooled tooltip lines can only go through the core.
local function ApplyFont(region, face, store, applyShared)
  if not CanChange(region) or not region.GetFont or not region.SetFont then return false end
  local path, size, flags = region:GetFont()
  if not (Glyphless(path) and type(size) == "number" and size > 0) then return false end
  if SharedTooltipLine(region) then return applyShared and applyShared(region) end
  if not region:SetFont(face, size, flags or "") then return false end
  if store and not store[region] then
    store[region] = {original = {path, size, flags}, applied = {region:GetFont()}}
  end
  return true
end

-- Back to the remembered font, unless something else has set another one since.
local function Restore(region, store)
  local saved = store[region]
  if not saved then return end
  store[region] = nil
  if CanChange(region) and not SharedTooltipLine(region) and SameFont({region:GetFont()}, saved.applied) then
    region:SetFont(saved.original[1], saved.original[2], saved.original[3])
  end
end

-- Button states select their font object again on every state change: a private copy of each
-- shared object, with our face, keeps the glyphs and the state's own colour.
local function FontCopy(source, face)
  if type(source) == "string" then source = _G[source] end
  if type(source) ~= "table" or not source.GetFont then return end
  local path, size, flags = source:GetFont()
  if not (Glyphless(path) and size) then return end
  local copy = copies[source]
  if not copy then
    fontCount = fontCount + 1
    copy = CreateFont("AAzerothOpenMapFont" .. fontCount)
    copies[source] = copy
  end
  copy:CopyFontObject(source)
  if copy:SetFont(face, size, flags or "") then return copy end
end

local STATES = {"Normal", "Highlight", "Disabled"}
local function ApplyButtonFonts(frame, face, store)
  for _, state in ipairs(STATES) do
    local get, set = frame["Get" .. state .. "FontObject"], frame["Set" .. state .. "FontObject"]
    if get and set then
      local current = get(frame)
      local copy = FontCopy(current, face)
      if copy and copy ~= current then
        set(frame, copy)
        if store then
          store[frame] = store[frame] or {}
          store[frame][state] = store[frame][state] or {font = current, copy = copy}
        end
      end
    end
  end
end

-- The dungeon view's map (its port and page) is map content: its pins' texts come through
-- Look:Font, and pins get no OnShow hooks (they show and hide as the map moves).
local function MapContent(frame)
  local view = _G.OpenMapDungeonView
  return type(view) == "table" and (frame == view.port or frame == view.page)
end

-- A frame and its descendants. `store` is set for pooled AceGUI widgets: every change is
-- remembered for the restore on release, and no scripts are hooked on frames others reuse.
local function Walk(frame, seen, face, store)
  if type(frame) ~= "table" or seen[frame] or not CanChange(frame) or MapContent(frame) then return end
  seen[frame] = true
  if IsType(frame, "GameTooltip") then return end
  if not store then owned[frame] = true end
  ApplyButtonFonts(frame, face, store and store.buttons)
  if IsType(frame, "EditBox") then ApplyFont(frame, face, store and store.regions) end
  if frame.GetRegions then
    for _, region in ipairs({frame:GetRegions()}) do
      if IsType(region, "FontString") then ApplyFont(region, face, store and store.regions) end
    end
  end
  if not store and not watched[frame] and frame.HookScript then
    watched[frame] = true
    -- Rows and texts made while a window was hidden: caught when it shows, coalesced.
    frame:HookScript("OnShow", function() Queue(frame) end)
  end
  if frame.GetChildren then
    for _, child in ipairs({frame:GetChildren()}) do Walk(child, seen, face, store) end
  end
  -- An AceGUI dropdown's list lives under UIParent, outside the window.
  local widget = store and rawget(frame, "obj")
  if type(widget) == "table" and type(widget.pullout) == "table" then
    Walk(widget.pullout.frame, seen, face, store)
  end
end

local function RestoreTree(frame, seen)
  if type(frame) ~= "table" or seen[frame] or not CanChange(frame) then return end
  seen[frame] = true
  local buttons = ace.buttons[frame]
  if buttons then
    ace.buttons[frame] = nil
    for state, entry in pairs(buttons) do
      if frame["Get" .. state .. "FontObject"](frame) == entry.copy then
        frame["Set" .. state .. "FontObject"](frame, entry.font)
      end
    end
  end
  Restore(frame, ace.regions)
  if frame.GetRegions then
    for _, region in ipairs({frame:GetRegions()}) do Restore(region, ace.regions) end
  end
  if frame.GetChildren then
    for _, child in ipairs({frame:GetChildren()}) do RestoreTree(child, seen) end
  end
end

local function Module()
  local modules = rawget(OpenMap, "modules")
  return type(modules) == "table" and type(modules.worldmap) == "table" and modules.worldmap or nil
end

local function AceDialog()
  return LibStub and LibStub("AceConfigDialog-3.0", true)
end

local function AceWindow()
  local dialog = AceDialog()
  local window = dialog and type(dialog.OpenFrames) == "table" and dialog.OpenFrames.OpenMap
  return type(window) == "table" and type(window.frame) == "table" and window or nil
end

local function Candidate(frame)
  if type(frame) == "table" and type(frame.GetRegions) == "function" and not watched[frame] then
    roots[frame] = true
    pending[frame] = true
  end
end

local function Discover()
  for _, name in ipairs(NAMED) do Candidate(_G[name]) end
  local mod = Module()
  if mod and type(mod.padRoots) == "table" then
    for _, frame in ipairs(mod.padRoots) do Candidate(frame) end
  end
  local stitch = rawget(OpenMap, "MapStitch")
  if type(stitch) == "table" and type(stitch.PinSets) == "function" then
    local ok, sets = pcall(stitch.PinSets)
    if ok and type(sets) == "table" then
      for _, set in pairs(sets) do
        local frame = type(set) == "table" and set.frame
        if type(frame) == "table" then
          pinFrames[frame] = true
          local parent = frame.GetParent and frame:GetParent()
          if parent then pinFrames[parent] = true end
        end
      end
    end
  end
end

Schedule = function()
  if scheduled then return end
  scheduled = true
  C_Timer.After(0, function()
    scheduled = false
    -- Kept until PLAYER_REGEN_ENABLED: nothing is changed in combat.
    if InCombatLockdown() then return end
    local face = Face()
    if discoverPending then
      discoverPending = false
      Discover()
    end
    local regions = pendingRegions
    pendingRegions = {}
    for region in pairs(regions) do ApplyFont(region, face) end
    local batch = pending
    pending = {}
    local seen = {}
    for frame in pairs(batch) do Walk(frame, seen, face) end
    if acePending then
      acePending = false
      local window = AceWindow()
      if window then Walk(window.frame, {}, face, ace) end
    end
  end)
end

Queue = function(frame)
  pending[frame] = true
  Schedule()
end

local function RequestDiscovery()
  discoverPending = true
  Schedule()
end

-- Content rebuilt in a window that is already open (no OnShow): the shown roots again.
local function RefreshShown()
  for frame in pairs(roots) do
    if frame.IsVisible and frame:IsVisible() then pending[frame] = true end
  end
  Schedule()
end

local function AddRoot(frame)
  if type(frame) ~= "table" or frame == _G.WorldMapFrame or frame == _G.UIParent then return end
  roots[frame] = true
  Queue(frame)
end

local function TooltipFontAPI()
  local root = _G.AzerothCeskyAPI
  if type(root) ~= "table" or type(root.GetInterface) ~= "function" then return end
  local ok, api = pcall(root.GetInterface, 1)
  if ok and type(api) == "table" and type(api.ApplyTooltipFont) == "function" then return api end
end

local function ApplySharedTooltipFont(api, region, delegated)
  if type(region.GetText) ~= "function" then return false end
  local text = region:GetText()
  if type(text) ~= "string" then return false end
  local ok, result = pcall(api.ApplyTooltipFont, region, text)
  if ok and type(result) == "table" and result.kind == "applied" then
    delegated[region] = api
    return true
  end
  return false
end

-- Restore private regions directly and ask the core about shared lines. The core may defer
-- restoration in combat and handles its own cleanup on clear/hide.
local hookedTooltips = setmetatable({}, weak)
local function InstallTooltip(tooltip, IsOurs)
  if not CanChange(tooltip) or hookedTooltips[tooltip] then return end
  local store, delegated = {}, {}
  hookedTooltips[tooltip] = true
  local refreshing = false
  local function RestoreAll()
    for region in pairs(store) do Restore(region, store) end
    for region, api in pairs(delegated) do
      delegated[region] = nil
      if type(api.RestoreTooltipFont) == "function" then pcall(api.RestoreTooltipFont, region) end
    end
  end
  hooksecurefunc(tooltip, "SetOwner", function(_, owner)
    if not IsOurs(owner) then RestoreAll() end
  end)
  tooltip:HookScript("OnHide", RestoreAll)
  hooksecurefunc(tooltip, "Show", function()
    if refreshing or not CanChange(tooltip) then return end
    local owner = tooltip.GetOwner and tooltip:GetOwner()
    if InCombatLockdown() or not IsOurs(owner) then
      RestoreAll()
      return
    end
    local face, changed = Face(), false
    local api
    local function ApplyShared(region)
      if api == nil then api = TooltipFontAPI() or false end
      return api and ApplySharedTooltipFont(api, region, delegated)
    end
    for _, region in ipairs({tooltip:GetRegions()}) do
      if IsType(region, "FontString") and ApplyFont(region, face, store, ApplyShared) then changed = true end
    end
    -- Wrapped lines measured again with the new metrics: once, and only after a change.
    if changed then
      refreshing = true
      tooltip:Show()
      refreshing = false
    end
  end)
end

local function Within(owner, test)
  local frame, depth = owner, 0
  while type(frame) == "table" and depth < 25 do
    if frame.IsForbidden and frame:IsForbidden() then return false end
    if test(frame) then return true end
    frame = frame.GetParent and frame:GetParent()
    depth = depth + 1
  end
  return false
end

local function OpenMapOwner(owner)
  return Within(owner, function(frame) return owned[frame] or pinFrames[frame] end)
end

local function AceOwner(owner)
  local window = AceWindow()
  return window ~= nil and Within(owner, function(frame) return frame == window.frame end)
end

-- Post-hooks only: return values and OpenMap's behaviour stay as they are.
local function HookIn(object, method, callback)
  if type(object) == "table" and type(object[method]) == "function" then
    hooksecurefunc(object, method, callback)
  end
end

local Look = rawget(OpenMap, "Look")
for _, method in ipairs({"Window", "Panel", "Dropdown"}) do
  HookIn(Look, method, function(_, frame) AddRoot(frame) end)
end
HookIn(Look, "Font", function(_, region)
  if type(region) == "table" then
    pendingRegions[region] = true
    Schedule()
  end
end)
local worldmap = Module()
HookIn(worldmap, "CreateSearch", function(parent) AddRoot(parent) end)
HookIn(worldmap, "RefreshPanel", RefreshShown)
HookIn(worldmap, "RefreshPins", RefreshShown)
-- The dungeon view is built on the first dungeon opened, usually with the map already shown, so
-- the map's OnShow came too early to find it. OpenView asks InsideThisDungeon right after building
-- it, on every open; a later open finds the view already hooked and does nothing.
HookIn(worldmap, "InsideThisDungeon", RequestDiscovery)
-- The page in Blizzard's settings that OpenMap registers at its PLAYER_LOGIN (Init.lua).
HookIn(_G.Settings, "RegisterCanvasLayoutCategory", function(frame, name)
  if name == "OpenMap" then AddRoot(frame) end
end)

local aceInstalled, mapHooked = false, false
local function InstallAce()
  local dialog, gui = AceDialog(), LibStub and LibStub("AceGUI-3.0", true)
  if aceInstalled or not (dialog and gui) then return end
  aceInstalled = true
  -- The options window (minimap right-click, or with the map off) is built from pooled AceGUI
  -- widgets that other addons reuse: changed while OpenMap's window holds them, restored when
  -- AceGUI takes them back. A newer AceGUI loaded later (load-on-demand) would drop this hook.
  HookIn(dialog, "FeedGroup", function(_, appName)
    if appName == "OpenMap" then
      acePending = true
      Schedule()
    end
  end)
  HookIn(gui, "Release", function(_, widget)
    if type(widget) == "table" and (next(ace.regions) or next(ace.buttons)) then
      RestoreTree(widget.frame, {})
    end
  end)
  if dialog.tooltip then InstallTooltip(dialog.tooltip, AceOwner) end
end

local function HookMap()
  local map = _G.WorldMapFrame
  if mapHooked or not CanChange(map) or not map.HookScript then return end
  mapHooked = true
  -- Only a trigger to look for OpenMap's new roots; Blizzard's map frame is not changed.
  map:HookScript("OnShow", RequestDiscovery)
end

local events = CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    InstallTooltip(GameTooltip, OpenMapOwner)
    InstallAce()
    HookMap()
    RequestDiscovery()
  elseif event == "ADDON_LOADED" then
    HookMap()
  elseif event == "PLAYER_REGEN_ENABLED" then
    Schedule()
  end
end)
