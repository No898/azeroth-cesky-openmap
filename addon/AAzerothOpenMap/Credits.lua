-- OpenMap builds its credits list (OpenMap.Credits) once, while its own files load (Credits.lua),
-- before this addon has filled OpenMap.L. Swap the English texts in it for the Czech ones.
local OpenMap = _G.OpenMap
if type(OpenMap) ~= "table" or type(OpenMap.L) ~= "table" or type(OpenMap.Credits) ~= "table" then return end
local L = OpenMap.L

local function Translate(list, depth)
	if depth > 4 then return end
	for key, value in pairs(list) do
		if type(value) == "string" then
			-- Only a text the catalogue has: names and anything else stay as they are.
			local czech = rawget(L, value)
			if type(czech) == "string" then list[key] = czech end
		elseif type(value) == "table" then
			Translate(value, depth + 1)
		end
	end
end

Translate(OpenMap.Credits, 1)
