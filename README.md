# Azeroth česky: OpenMap

Samostatný český překlad mapového addonu [OpenMap](https://www.curseforge.com/wow/addons/openmap), spravovaný projektem [Azeroth česky](https://github.com/No898/azeroth-cesky).

**Verze `0.1.2` pro WoW: Forever 1.60.1 a OpenMap 0.8.16.** Přeloženo je všech **631 textů lokalizačního katalogu OpenMapu**: nabídka mapy, nastavení, nápovědy, značky na mapě, kreslení, mapy dungeonů, zprávy v chatu i okno novinek. Modul přibaluje font s českými znaky pro vlastní okna OpenMapu. Herní ověření zatím neproběhlo.

## Instalace

1. Nainstaluj [OpenMap](https://www.curseforge.com/wow/addons/openmap).
2. Stáhni instalační balíček `AAzerothOpenMap-<verze>.zip` z příloh v [Releases](https://github.com/No898/azeroth-cesky-openmap/releases). GitHub tlačítko **Code → Download ZIP** stahuje vývojové zdroje, nikoli instalační balíček.
3. Při vypnuté hře rozbal složku `AAzerothOpenMap` do `Interface/AddOns` svého klienta WoW: Forever. Složku nepřejmenovávej.
4. Ve výběru addonů zapni **OpenMap** i **Azeroth cesky: OpenMap** a přihlas se do hry.

```text
Interface/AddOns/
├── OpenMap/
└── AAzerothOpenMap/
    ├── AAzerothOpenMap.toc
    ├── Translations.lua
    ├── Bindings.lua
    ├── Credits.lua
    ├── LateTexts.lua
    ├── Fonts.lua
    ├── Fonts/
    │   ├── GentiumBook-Regular.ttf
    │   └── OFL.txt
    └── Textures/
        └── AddonLogo.tga
```

Čeština se použije automaticky. Hlavní addon **Azeroth česky není potřeba**. Pro návrat k jazyku herního klienta vypni **Azeroth cesky: OpenMap** a znovu načti rozhraní. Při aktualizaci nahraď celou složku a restartuj klienta.

## Co se překládá

- Vlastní texty OpenMapu: nabídka a oblíbená tlačítka, nastavení, nápovědy, značky na mapě a jejich sdílení, kreslení a poznámky, mapy dungeonů, letové trasy, okno novinek a poděkování, hlášení problému a zprávy v chatu.
- Názvy klávesových zkratek OpenMapu v nastavení kláves.
- Nové texty, pro které ještě nemáme překlad, OpenMap automaticky zobrazí anglicky.

Co zůstává v originále:

- Názvy zón, měst, dungeonů a bossů dodává hra, ne OpenMap.
- Popisek addonu v seznamu addonů patří OpenMapu.
- Několik textů, které si OpenMap uloží už při svém načtení do soukromých proměnných: hodnost vzácných nepřátel v nápovědě obyvatel (Rare, Rare Elite), příjemce v hlášce o sdílení značek (your group, your guild), druhy poznámek v hlášení problému (Fix this, Look into this, Idea) a názvy barev značek v nápovědě.
- Slovo „Level“ v nápovědách obyvatel, přátel a úkolů v dungeonu. OpenMap ho bere z herního globálního textu, který modul záměrně nemění; česky je jen v záhlaví mapy dungeonu.
- Název předmětu Hearthstone (tlačítko v nabídce). Názvy předmětů zůstávají anglicky jako v hlavním Azeroth česky.
- Chat používá sdílený herní font. Bez hlavního Azeroth česky proto mohou zprávy OpenMapu v chatu ukazovat místo některých českých znaků čtverečky.
- Sdílené herní nápovědy, které OpenMap používá i pro své značky a tlačítka, dostanou český font jen od hlavního Azeroth česky 0.8.10 nebo novějšího. Se starší verzí nebo bez něj zůstávají přeložené ve stávajícím fontu nápovědy a místo některých českých znaků se v nich mohou objevit čtverečky.

Jde o komunitní překlad přes veřejnou tabulku textů OpenMapu (`OpenMap.L`). Balíček neobsahuje samotný OpenMap, nemění jeho soubory, uložená nastavení ani mapová data. TOC cílí pouze na Forever (`16001`).

## Vývoj a kontrola

Potřebuješ Python 3.9 nebo novější. Při běžném hraní Python ani žádný nástroj nepotřebuješ.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/catalog.py fetch
.venv/bin/python scripts/catalog.py check
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/catalog.py package
```

`fetch` stáhne připnuté soubory OpenMapu z konkrétního commitu vydání a ověří jejich SHA-256. Testy spouštějí Lua přes `lupa`; nepouštějí WoW. Instalační ZIP a jeho kontrolní součet vzniknou v `dist/`.

Překlady se upravují v [`locales/csCZ.json`](locales/csCZ.json) (anglický text → český). Po úpravě spusť `python3 scripts/catalog.py build`. Vygenerovaný `Translations.lua` se ukládá do repozitáře, ale neupravuje ručně.

Postup aktualizace: [CONTRIBUTING.md](CONTRIBUTING.md). Kontrola ve hře: [docs/GAME_TEST.md](docs/GAME_TEST.md). Architektura: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Autoři

OpenMap: **Ji Unit a přispěvatelé původního projektu** (licence MIT, grafika mapy patří Blizzardu). Český překlad: **Azeroth česky / No898**.

Přibalený nezměněný **Gentium Book 7.000 Regular**: Copyright (c) 2003–2025 SIL Global. Licence SIL Open Font License 1.1 je v `Fonts/OFL.txt`.

English: standalone Czech translation for the OpenMap world map addon, filling OpenMap's public text table `OpenMap.L`. Requires OpenMap. Version 0.1.2 targets WoW: Forever 1.60.1 and OpenMap 0.8.16. In-game verification is pending.
