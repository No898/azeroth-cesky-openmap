"""Build the Czech OpenMap addon and detect upstream changes without executing upstream Lua."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADDON = "AAzerothOpenMap"
CACHE = ROOT / ".cache"
STRINGS = "tools/locale/strings.json"
# OpenMap's own TOC Notes line: it is OpenMap's, not runtime text, so we cannot translate it.
NOTES_KEY = "@toc-notes"

# Same contract as OpenMap's tools/locale/translate.py (MIT): placeholders by argument
# position and type, plus colour codes, textures, line breaks and slash commands.
SPEC = re.compile(r"%(?:(\d+)\$)?[-+ #0]*\d*(?:\.\d+)?([sdfgixXcq%])")
COLOUR = re.compile(r"\|c[0-9a-fA-F]{8}")
TEXTURE = re.compile(r"\|T[^|]*\|t")
COMMAND = re.compile(r"/openmap(?: \w+)?")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def specs(text):
    """Format specifiers as the arguments they take: sorted [(argument number, type)]."""
    out, number = [], 0
    for match in SPEC.finditer(text):
        if match[2] == "%":
            continue
        number += 1
        out.append((int(match[1]) if match[1] else number, match[2].replace("i", "d")))
    return sorted(out)


def marks(text):
    return {
        "colours": sorted(COLOUR.findall(text)),
        "resets": text.count("|r"),
        "textures": sorted(TEXTURE.findall(text)),
        "newlines": text.count("\n"),
        "commands": sorted(COMMAND.findall(text)),
    }


def signature(text):
    return {"sha256": digest(text.encode("utf-8")), "specs": specs(text), "marks": marks(text)}


def metadata():
    return read_json(ROOT / "locales/upstream.json")


def translations():
    return read_json(ROOT / "locales/csCZ.json")


def runtime_keys(upstream):
    return {key for key in upstream["strings"] if key != NOTES_KEY}


def parse_strings(data):
    """OpenMap's exported catalogue: a list of {en, where[, text]} rows."""
    rows = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Unsupported strings.json shape")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("en"), str) or not isinstance(row.get("where"), list):
            raise ValueError(f"Unsupported strings.json row: {row!r}"[:200])
        if row["en"] in result:
            raise ValueError(f"Duplicate English text: {row['en']}")
        result[row["en"]] = row
    return result


def validate(catalogue, upstream):
    issues = []
    expected = runtime_keys(upstream)
    for key in sorted(expected - catalogue.keys()):
        issues.append(f"Missing translation: {key}")
    for key in sorted(catalogue.keys() - expected):
        issues.append(f"Unknown translation: {key}")
    for key in sorted(expected & catalogue.keys()):
        value = catalogue[key]
        if not isinstance(value, str) or not value.strip():
            issues.append(f"Empty/non-string translation: {key}")
            continue
        if specs(value) != specs(key):
            issues.append(f"Changed placeholders: {key}")
        if marks(value) != marks(key):
            issues.append(f"Changed colour codes, textures, line breaks or commands: {key}")
        if any(ord(character) < 32 and character not in "\n\t" for character in value):
            issues.append(f"Unsupported control character: {key}")
    return issues


def lua_string(text):
    return json.dumps(text, ensure_ascii=False)


def render(catalogue, upstream):
    lines = [
        "-- Generated from locales/csCZ.json; edit the catalogue, not this file.",
        f"-- Czech translation maintained by Azeroth česky. OpenMap {upstream['version']}.",
        "-- Loads after OpenMap (## Dependencies) and fills its public text table OpenMap.L.",
        "local OpenMap = _G.OpenMap",
        'if type(OpenMap) ~= "table" or type(OpenMap.L) ~= "table" then return end',
        "local L = OpenMap.L",
        "",
    ]
    for key, value in sorted(catalogue.items()):
        lines.append(f"L[{lua_string(key)}] = {lua_string(value)}")
    return "\n".join(lines + [""])


def check():
    upstream, catalogue = metadata(), translations()
    problems = validate(catalogue, upstream)
    target = ROOT / "addon" / ADDON / "Translations.lua"
    if not target.exists() or target.read_text(encoding="utf-8") != render(catalogue, upstream):
        problems.append("Generated Lua is stale; run python3 scripts/catalog.py build")
    toc = (target.parent / f"{ADDON}.toc").read_text(encoding="utf-8")
    if not re.search(r"^## Dependencies: OpenMap\n", toc, re.M):
        problems.append("TOC must depend on OpenMap so that OpenMap.L exists first")
    if re.search(r"^## LoadOnDemand:", toc, re.M):
        problems.append("Translation must load eagerly")
    version = (ROOT / "VERSION").read_text().strip()
    if f"## Version: {version}\n" not in toc:
        problems.append("TOC and VERSION disagree")
    if problems:
        raise ValueError("\n".join(problems))
    print(f"OK: {len(catalogue)}/{len(runtime_keys(upstream))} translations, placeholders, markup, TOC and generated Lua")


PACKAGE_FILES = [
    "AAzerothOpenMap.toc", "Translations.lua", "Bindings.lua", "Credits.lua", "LateTexts.lua",
    "Fonts.lua", "Fonts/GentiumBook-Regular.ttf", "Fonts/OFL.txt", "Textures/AddonLogo.tga",
]


def package():
    check()
    version = (ROOT / "VERSION").read_text().strip()
    target = ROOT / "dist" / f"{ADDON}-{version}.zip"
    target.parent.mkdir(exist_ok=True)
    files = {f"{ADDON}/{name}": ROOT / "addon" / ADDON / name for name in PACKAGE_FILES}
    files[f"{ADDON}/README.md"] = ROOT / "README.md"
    files[f"{ADDON}/CHANGELOG.md"] = ROOT / "CHANGELOG.md"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    checksum = digest(target.read_bytes())
    target.with_suffix(".zip.sha256").write_text(f"{checksum}  {target.name}\n")
    print(f"Packaged {target.name}: {checksum}")


def cached(path):
    """A pinned upstream file at the configured commit, downloaded once into .cache/."""
    upstream = metadata()
    expected = upstream["files"][path]
    target = CACHE / f"openmap-{upstream['commit']}" / path
    if not target.exists():
        url = f"https://raw.githubusercontent.com/{upstream['repository']}/{upstream['commit']}/{path}"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        if digest(data) != expected:
            raise ValueError(f"Upstream checksum mismatch: {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if digest(target.read_bytes()) != expected:
        raise ValueError(f"Cached upstream checksum mismatch: {path}")
    return target


def fetch():
    for path in metadata()["files"]:
        print(cached(path))


def compare(path):
    before = metadata()["strings"]
    current = parse_strings(path.read_bytes())
    added = sorted(current.keys() - before.keys())
    removed = sorted(before.keys() - current.keys())
    report = {"added": added, "removed": removed,
              "where": {key: current[key]["where"] for key in added}}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return bool(added or removed)


def snapshot():
    upstream = metadata()
    current = parse_strings(cached(STRINGS).read_bytes())
    upstream["strings"] = {key: {"where": row["where"]} for key, row in sorted(current.items())}
    write_json(ROOT / "locales/upstream.json", upstream)
    print(f"Recorded {len(upstream['strings'])} source texts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch", "build", "check", "package", "compare", "snapshot"])
    parser.add_argument("--strings", type=Path, help="strings.json of a newer OpenMap (tools/locale/strings.json)")
    args = parser.parse_args()
    if args.command == "compare" and not args.strings:
        parser.error("--strings is required")
    if args.command == "fetch":
        fetch()
    elif args.command == "snapshot":
        snapshot()
    elif args.command == "compare":
        raise SystemExit(1 if compare(args.strings) else 0)
    elif args.command == "build":
        upstream, catalogue = metadata(), translations()
        problems = validate(catalogue, upstream)
        if problems:
            raise ValueError("\n".join(problems))
        (ROOT / "addon" / ADDON / "Translations.lua").write_text(render(catalogue, upstream), encoding="utf-8")
        check()
    elif args.command == "check":
        check()
    else:
        package()


if __name__ == "__main__":
    main()
