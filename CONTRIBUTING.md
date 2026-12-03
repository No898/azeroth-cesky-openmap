# Přispívání a aktualizace

## Překlady

Upravuj `locales/csCZ.json`, UTF-8, dva mezerníky. Klíčem je přesný anglický text z OpenMapu, hodnotou český překlad. Používej stručnou češtinu a tykání, jako herní rozhraní. Zachovej formátovací značky (`%s`, `%d`, `%.1f` …) ve stejném počtu a typu; pořadí lze změnit jen pozicemi (`%2$s … %1$s`). Barevné kódy `|cff…|r`, textury `|T…|t`, konce řádků a příkazy `/openmap …` musí zůstat beze změny. Pozor na znak `%` v běžném textu: `100% se` by se četlo jako `%s`, proto za `%` dávej čárku, tečku nebo jiné slovo.

Text ve tvaru `Klávesa: co udělá` OpenMap obarví zlatě až po první dvojtečku. Před ni proto patří jen ovládání (`Kliknutí:`, `Pravé kliknutí:`, `Shift + kliknutí:`).

Základní slovník:

| Originál | Překlad |
| --- | --- |
| Map pin | Značka na mapě (zkráceně značka) |
| Waypoint | Navigační bod |
| Follow | Sledovat |
| Raid mark | Raidový symbol |
| Quest log | Deník úkolů |
| World map | Mapa světa |
| Flight master | Správce větrných jezdců |
| Townsfolk | Obyvatelé měst |
| Rare / Rare Elite | Vzácný / Vzácný elitní |
| Spirit healer | Duchovní léčitel |
| Party / Group / Guild | Družina / Skupina / Cech |
| Zoom in / out | Přiblížit / oddálit |
| Drawing / Quill | Kresba / Brk |

Názvy addonů (Questie, TomTom, NeedRoll, Dungeon Journal …), jména autorů a názvy míst se nepřekládají. Pojmy hlavního projektu vede slovníček [Azeroth česky](https://github.com/No898/azeroth-cesky).

Po změně spusť `build`, `check` a testy podle README a přidej záznam do CHANGELOG.

## Nová verze OpenMapu

1. Ve stažené nové verzi OpenMapu (nebo v jeho repozitáři u tagu vydání) najdi `tools/locale/strings.json`.
2. Spusť `python3 scripts/catalog.py compare --strings /cesta/strings.json`. Vypíše nové a odstraněné texty s místem použití. Návratový kód 1 znamená změny k revizi, 0 shodu.
3. Přelož nové texty v `locales/csCZ.json` a odstraněné smaž.
4. V `locales/upstream.json` aktualizuj `version`, `tag`, `commit`, `checked_on`, odkazy a SHA-256 v `files` a `forever_zip`. Potom spusť `fetch` a `snapshot`, které převezmou nový katalog.
5. Zkontroluj, že OpenMap stále vystavuje `_G.OpenMap` s tabulkou `L` a že se nezměnily názvy klávesových zkratek v `Map/Panel.lua` ani struktura `Credits.lua`. Testy to ověřují proti připnutým souborům.
6. Spusť `build`, testy a `package`, aktualizuj `VERSION`, `## Version` v TOC, changelog a README.

## Distribuce

Balíček vytvoří `python3 scripts/catalog.py package`. Obsahuje pouze složku `AAzerothOpenMap`: TOC, překlady, moduly Bindings/Credits/Fonts, font s licencí OFL, logo, README a changelog. Publikuj připravený ZIP, ne zdrojový archiv GitHubu. Ruční workflow `publish.yml` odešle ZIP z existujícího GitHub vydání na CurseForge a Wago, jakmile budou nastavené proměnné a tokeny repozitáře. Projekty: CurseForge `1848552`, Wago `b6mzlDKP`; proměnné repozitáře `CURSEFORGE_PROJECT_ID` a `WAGO_PROJECT_ID` je obsahují. OpenMap (projekt `1735937`) je na CurseForge nastavený jako Required Dependency.
