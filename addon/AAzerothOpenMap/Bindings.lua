-- OpenMap names its key bindings once, while its own files load (Map/Panel.lua), before this
-- addon has filled OpenMap.L. Name them again from the Czech texts, with the same prefix.
local OpenMap = _G.OpenMap
if type(OpenMap) ~= "table" or type(OpenMap.L) ~= "table" then return end
local L = OpenMap.L

local BINDINGS = {
	FIND = "Find me", SEARCH = "Find a place", PIN = "Drop a pin", PINS = "Pins", QUILL = "Quill",
	QUESTLOG = "Quest log", MENU = "The map's menu",
}

for key, english in pairs(BINDINGS) do
	local name = "BINDING_NAME_OPENMAP_" .. key
	-- Only a name OpenMap itself set from this English text; never another addon's or a newer form.
	if _G[name] == "OpenMap: " .. english then
		_G[name] = "OpenMap: " .. L[english]
	end
end
