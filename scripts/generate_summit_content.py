import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import quote, urlsplit


ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "gipfelseite.js"
LINKS_PATH = ROOT / "data" / "Touren-links.js"
ENTRY_PATTERN = re.compile(
    r'^\s{4}(?:"(?P<quoted>[^"]+)"|(?P<plain>[\w-]+)):\s*\{\s*$',
    re.MULTILINE,
)
TOUR_PATTERN = re.compile(
    r'^\s{6}tour:\s*(?P<value>"(?:[^"\\]|\\.)*")\s*,\s*$',
    re.MULTILINE,
)
PAGE_PATTERN = re.compile(r'\bdata-summit="([^"]+)"')
TOUR_ELEMENT = re.compile(r'(<p\s+data-tour\s*>)(.*?)(</p\s*>)', re.DOTALL)
PLAN_LINK = re.compile(
    r'<a class="plan-link" data-plan="tour" href="[^"]*">.*?</a>', re.DOTALL
)
DETAILS_LINK = re.compile(
    r'<a class="plan-link" data-tour-details href="[^"]*"'
    r' target="_blank" rel="noopener noreferrer">.*?</a>\s*',
    re.DOTALL,
)


def extract_descriptions(source):
    start = source.find("  const summits = {")
    end = source.find("\n  };", start)
    if start == -1 or end == -1:
        raise ValueError("Gipfeldaten in data/gipfelseite.js nicht gefunden.")

    section = source[start:end]
    entries = list(ENTRY_PATTERN.finditer(section))
    if not entries:
        raise ValueError("Keine Gipfeleinträge gefunden.")

    descriptions = {}
    for index, entry in enumerate(entries):
        key = entry.group("quoted") or entry.group("plain")
        if key in descriptions:
            raise ValueError(f"Doppelter Gipfeleintrag: {key}")
        entry_end = entries[index + 1].start() if index + 1 < len(entries) else len(section)
        matches = list(TOUR_PATTERN.finditer(section, entry.end(), entry_end))
        if len(matches) != 1:
            raise ValueError(f"Für {key} muss genau ein tour-Text als JSON-Zeichenkette vorliegen.")
        description = json.loads(matches[0].group("value"))
        if not description.strip():
            raise ValueError(f"Der tour-Text für {key} ist leer.")
        descriptions[key] = description
    return descriptions


def update_page(source, description, page_name):
    matches = list(TOUR_ELEMENT.finditer(source))
    if len(matches) != 1:
        raise ValueError(f"In {page_name} muss genau ein <p data-tour> vorhanden sein.")
    match = matches[0]
    return (
        source[:match.start(2)]
        + html.escape(description, quote=False)
        + source[match.end(2):]
    )


def extract_links(source):
    prefix = "window.outdooractiveLinks = Object.freeze("
    source = source.strip()
    if not source.startswith(prefix) or not source.endswith(");"):
        raise ValueError("Tourenlinks haben ein unerwartetes Format.")

    def unique_entries(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Doppelter Tourenlink: {key}")
            result[key] = value
        return result

    links = json.loads(source[len(prefix):-2], object_pairs_hook=unique_entries)
    if not isinstance(links, dict):
        raise ValueError("Tourenlinks müssen ein Objekt sein.")
    for key, url in links.items():
        if not isinstance(url, str):
            raise ValueError(f"Ungültiger Tourenlink für {key}.")
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Ungültiger Tourenlink für {key}: {url}")
    return links


def update_links(source, key, url, page_name):
    if len(DETAILS_LINK.findall(source)) > 1:
        raise ValueError(f"Mehrere Details-Links in {page_name}.")
    source = DETAILS_LINK.sub("", source)
    matches = list(PLAN_LINK.finditer(source))
    if len(matches) != 1:
        raise ValueError(f"In {page_name} muss genau ein Tourplanungslink vorhanden sein.")
    details = (
        f'<a class="plan-link" data-tour-details href="{html.escape(url, quote=True)}"'
        ' target="_blank" rel="noopener noreferrer">Details'
        ' <span aria-hidden="true">↗</span></a>'
    )
    plan_url = f"planung.html?gipfel={quote(key, safe='')}&art=tour"
    plan = (
        f'<a class="plan-link" data-plan="tour" href="{html.escape(plan_url, quote=True)}">'
        'Tour planen <span aria-hidden="true">↗</span></a>'
    )
    match = matches[0]
    return source[:match.start()] + details + " " + plan + source[match.end():]


def main():
    parser = argparse.ArgumentParser(description="Erzeugt statische Tourenbeschreibungen und Links.")
    parser.add_argument("--check", action="store_true", help="Prüft die generierten HTML-Seiten.")
    args = parser.parse_args()

    descriptions = extract_descriptions(DATA_PATH.read_text(encoding="utf-8"))
    links = extract_links(LINKS_PATH.read_text(encoding="utf-8"))
    pages = {}
    for path in ROOT.glob("*.html"):
        source = path.read_bytes().decode("utf-8")
        page_ids = PAGE_PATTERN.findall(source)
        if not page_ids:
            continue
        if len(page_ids) != 1:
            raise ValueError(f"Mehrere Gipfelkennungen in {path.name}.")
        key = page_ids[0]
        if key in pages:
            raise ValueError(f"Gipfelkennung {key} auf mehreren Seiten gefunden.")
        pages[key] = (path, source)

    missing = descriptions.keys() - pages.keys()
    extra = pages.keys() - descriptions.keys()
    missing_links = pages.keys() - links.keys()
    extra_links = links.keys() - pages.keys()
    if missing or extra or missing_links or extra_links:
        raise ValueError(
            f"Gipfel ohne Seite: {', '.join(sorted(missing)) or 'keine'}; "
            f"Seiten ohne Gipfeldaten: {', '.join(sorted(extra)) or 'keine'}; "
            f"Seiten ohne Tourenlink: {', '.join(sorted(missing_links)) or 'keine'}; "
            f"Tourenlinks ohne Seite: {', '.join(sorted(extra_links)) or 'keine'}."
        )

    updates = []
    for key, (path, source) in pages.items():
        updated = update_page(source, descriptions[key], path.name)
        updated = update_links(updated, key, links[key], path.name)
        if updated != source:
            updates.append((path, updated))

    if args.check and updates:
        raise ValueError(
            "Tourenbeschreibungen oder Links nicht aktuell: "
            + ", ".join(path.name for path, _ in updates)
            + ". Bitte python scripts/generate_summit_content.py ausführen."
        )
    for path, updated in updates:
        path.write_bytes(updated.encode("utf-8"))
        print(f"Aktualisiert: {path.name}")
    print(f"Gipfelinhalte {'geprüft' if args.check else 'erzeugt'}: {len(pages)} Seiten.")


if __name__ == "__main__":
    main()
