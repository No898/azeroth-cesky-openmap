# Napojení na OpenMap

Rozhodnutí z 3. 12. 2026: samostatný addon s českým katalogem podle vzoru [Azeroth česky: Auctionator](https://github.com/No898/azeroth-cesky-auctionator). OpenMap nemá rozhraní pro jazyk, který klient neumí: jeho jazykové soubory se načítají podle `GetLocale()` (`[AllowLoadTextLocale …]` v TOC) a čeština mezi jazyky klienta není. Proto překlad nepatří do upstream `Locales/`, ale do samostatného modulu.

```text
OpenMap.toc
  → Core.lua: _G.OpenMap = ns; ns.L = tabulka s anglickou zálohou (__index vrací klíč)
  → Locales/<jazyk klienta>.lua, Credits.lua, Map/*.lua …
AAzerothOpenMap.toc (## Dependencies: OpenMap, načte se až po něm)
  → Translations.lua: zapíše české hodnoty do OpenMap.L
  → Bindings.lua: znovu pojmenuje klávesové zkratky
  → Credits.lua: přeloží seznam poděkování
  → Fonts.lua: font s českými znaky pro okna OpenMapu
```

OpenMap čte texty přes `ns.L["anglický text"]` většinou až ve chvíli, kdy je zobrazuje (nastavení se staví ve funkci `Options()`, nápovědy při najetí). Proto stačí naplnit `OpenMap.L` po jeho načtení.

## Texty uložené při načtení OpenMapu

Několik míst čte `L[...]` už při načtení vlastních souborů OpenMapu, tedy dřív, než modul naplní tabulku:

| Místo v OpenMapu 0.8.16 | Řešení |
| --- | --- |
| `Map/Panel.lua`: globální `BINDING_NAME_OPENMAP_*` | `Bindings.lua` je přepíše, jen pokud stále obsahují přesně `OpenMap: <anglický text>`. |
| `Credits.lua`: tabulka `ns.Credits` | `Credits.lua` v ní nahradí řetězce, které jsou klíčem katalogu; jména zůstanou. |
| `Map/Townsfolk.lua`: lokální `RANK` (Rare, Rare Elite) | Nelze, lokální proměnná. Zůstane anglicky. |
| `Map/Pins.lua`: lokální `SHARE_TO` (your group, your guild) | Nelze, lokální proměnná. Zůstane anglicky. |

Čistým řešením by byl háček v OpenMapu, který by překlad převzal před načtením jeho souborů (obdoba `AUCTIONATOR_LOCALES_OVERRIDE`). Návrh pro autory OpenMapu zatím nebyl odeslán.

## Katalog a kontroly

`locales/upstream.json` připíná vydání (tag, commit, SHA-256 ZIPu pro Forever a jednotlivých stahovaných souborů) a seznam anglických textů z upstream `tools/locale/strings.json` s místy použití. Položka `@toc-notes` je popisek v TOC OpenMapu; nepřekládá se, protože patří OpenMapu.

Kontrola překladu přebírá pravidla upstream `tools/locale/translate.py` (MIT): stejné formátovací značky podle pozice a typu, stejné barevné kódy, textury, konce řádků a příkazy `/openmap`. `check` navíc hlídá úplnost katalogu, aktuálnost vygenerovaného Lua, závislost v TOC a shodu verze.

## Font

Herní fonty klienta Forever (FRIZQT__, ARIALN, MORPHEUS, skurri) nemají české znaky. Modul přibaluje nezměněný `GentiumBook-Regular.ttf` z Gentium Book 7.000 (SIL Open Font License 1.1, licence v `Fonts/OFL.txt`), stejný soubor jako hlavní Azeroth česky a companion Auctionatoru:

| Soubor | SHA-256 |
| --- | --- |
| GentiumBook-Regular.ttf | `2027f6a864e5a9907c113438969d1d03fa91dfdd1a3885fa0fdeb496f0f682e4` |
| OFL.txt | `dcae5818b104b6cb24334bb4c92f7896d1ac988529ca4654ff21361a7b5b94ee` |
| Textures/AddonLogo.tga | `d77aca7a828495d8aad59d2c968b66da0164f7d9bea811734cbb8f8b81b66b33` |

Ikona v seznamu addonů je vlastní logo „Azeroth Česky OpenMap“ od autora (zadání 3. 12. 2026), zmenšené na 256 × 256 px a uložené jako nekomprimovaná 24bitová TGA se stejnými parametry jako logo ostatních companionů.

Podrobnosti fontové vrstvy popisuje komentář v `Fonts.lua`.

## Referenční upstream

- [OpenMap 0.8.16](https://github.com/openmap-world/openmap/releases/tag/v0.8.16), commit `fa2df50540b31a25c8b4e5ae632e3edc444b2932`, licence MIT.
- `OpenMap/Core.lua`: vytvoření `ns.L` a `_G.OpenMap`.
- `tools/locale/README.md` a `translate.py`: zásady překladu a kontrola formátu.
