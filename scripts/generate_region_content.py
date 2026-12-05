import argparse
import html
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REGION_DESCRIPTIONS_PATH = ROOT / "data" / "regionDescriptions.json"
SUMMITS_PATH = ROOT / "data" / "summits.js"
REGIONS_PATH = ROOT / "data" / "mountainRegions.js"
START_MARKER = "<!-- region-content:start -->"
END_MARKER = "<!-- region-content:end -->"


def extract_summits():
    source = SUMMITS_PATH.read_text(encoding="utf-8")
    start = source.find("window.BahnbergeData.summits = [")
    end = source.find("];", start)
    if start == -1 or end == -1:
        raise ValueError(f"Gipfelliste nicht gefunden in {SUMMITS_PATH.name}.")

    summits = []
    for match in re.finditer(r"\{([^{}]*)\}", source[start:end]):
        entry = match.group(1)
        name_match = re.search(r'\bname:\s*"([^"]+)"', entry)
        page_match = re.search(r'\bpage:\s*"([^"]+\.html)"', entry)
        if name_match and page_match:
            summits.append({"name": name_match.group(1), "page": page_match.group(1)})

    if not summits:
        raise ValueError(f"Keine Gipfeleinträge in {SUMMITS_PATH.name} gefunden.")
    return summits


def extract_region_assignments():
    source = REGIONS_PATH.read_text(encoding="utf-8")
    start = source.find("window.BahnbergeData.summitRegionAssignments = {")
    end = source.find("};", start)
    if start == -1 or end == -1:
        raise ValueError(f"Regionszuordnungen nicht gefunden in {REGIONS_PATH.name}.")

    assignments = {}
    section = source[start:end]
    for page, region in re.findall(r'"([^"]+\.html)"\s*:\s*"([^"]+)"', section):
        if page in assignments:
            raise ValueError(f"Doppelte Regionszuordnung für {page}.")
        assignments[page] = region
    return assignments


def read_source(path):
    return path.read_bytes().decode("utf-8")


def find_region_pages():
    pages = {}
    body_pattern = re.compile(
        r'<body\b(?=[^>]*\bdata-map-mode="region")'
        r'(?=[^>]*\bdata-region-page="([^"]+)")[^>]*>',
        re.IGNORECASE,
    )
    heading_pattern = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)

    for page in ROOT.glob("*.html"):
        source = read_source(page)
        body_match = body_pattern.search(source)
        if not body_match:
            continue
        region_page = body_match.group(1)
        heading_match = heading_pattern.search(source)
        if not heading_match:
            raise ValueError(f"Regionsname <h1> fehlt in {page.name}.")
        region_name = html.unescape(re.sub(r"<[^>]+>", "", heading_match.group(1))).strip()
        if region_page != page.name:
            raise ValueError(f"Regionsseite {page.name} verweist auf {region_page}.")
        if region_page in pages:
            raise ValueError(f"Doppelte Regionsseite: {region_page}.")
        pages[region_page] = (page, source, region_name)
    return pages


def render_region_content(description, summits):
    if summits:
        summit_items = "\n".join(
            f'    <li><a href="{html.escape(summit["page"], quote=True)}">'
            f'{html.escape(summit["name"])}</a></li>'
            for summit in summits
        )
        summit_markup = f'<ul class="region-summit-list">\n{summit_items}\n  </ul>'
    else:
        summit_markup = (
            '<p class="region-empty">'
            "Für diese Region sind derzeit keine Gipfelseiten zugeordnet."
            "</p>"
        )

    return "\n".join(
        [
            '<section class="region-content" aria-labelledby="region-content-title">',
            f'  <p class="region-description">{html.escape(description)}</p>',
            '  <h2 id="region-content-title">Gipfel und Ziele in der Region</h2>',
            f"  {summit_markup}",
            "</section>",
        ]
    )


def update_page(source, content, check_only, page_name):
    newline = "\r\n" if "\r\n" in source else "\n"
    has_start = START_MARKER in source
    has_end = END_MARKER in source
    if has_start != has_end:
        raise ValueError(f"Unvollständige Inhaltsmarkierungen in {page_name}.")

    content_lines = content.split("\n")
    block = newline.join(
        [f"    {START_MARKER}"]
        + [f"    {line}" for line in content_lines]
        + [f"    {END_MARKER}"]
    ) + newline

    if has_start:
        start_index = source.find(START_MARKER)
        end_index = source.find(END_MARKER, start_index)
        if end_index == -1:
            raise ValueError(f"Fehlende Endmarkierung in {page_name}.")
        block_start = source.rfind("\n", 0, start_index) + 1
        block_end = source.find("\n", end_index)
        if block_end == -1:
            block_end = len(source)
        else:
            block_end += 1
        updated = source[:block_start] + block + source[block_end:]
    else:
        closing_tag = "</main>"
        closing_index = source.find(closing_tag)
        if closing_index == -1:
            raise ValueError(f"Kein schließendes </main> in {page_name} gefunden.")
        block_start = source.rfind("\n", 0, closing_index) + 1
        if source[block_start:closing_index].strip():
            raise ValueError(f"</main> steht nicht auf einer eigenen Zeile in {page_name}.")
        updated = source[:block_start] + block + source[block_start:]

    if updated != source and check_only:
        raise ValueError(
            f"{page_name} ist nicht aktuell; bitte "
            "python scripts/generate_region_content.py ausführen."
        )
    return updated


def main():
    parser = argparse.ArgumentParser(description="Erzeugt statische Inhalte für Regionsseiten.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Prüft, ob die Regionsseiten mit den Quelldaten übereinstimmen.",
    )
    args = parser.parse_args()

    descriptions = json.loads(REGION_DESCRIPTIONS_PATH.read_text(encoding="utf-8"))
    summits = extract_summits()
    assignments = extract_region_assignments()
    pages = find_region_pages()
    summit_pages = {summit["page"] for summit in summits}
    regions = {region_info[2] for region_info in pages.values()}
    errors = []

    for page, region in assignments.items():
        if page not in summit_pages:
            errors.append(f"Unbekannte Gipfelseite in Zuordnung: {page}")
        if region not in regions:
            errors.append(f"Unbekannte Region in Zuordnung für {page}: {region}")
    for summit in summits:
        if summit["page"] not in assignments:
            errors.append(f"Für „{summit['name']}“ fehlt eine Regionszuordnung.")
        if not (ROOT / summit["page"]).is_file():
            errors.append(f"Gipfelseite nicht gefunden: {summit['page']}")

    missing_descriptions = set(pages) - set(descriptions)
    extra_descriptions = set(descriptions) - set(pages)
    for page in sorted(missing_descriptions):
        errors.append(f"Beschreibung für {page} fehlt.")
    for page in sorted(extra_descriptions):
        errors.append(f"Beschreibung ohne Regionsseite: {page}")

    if errors:
        raise ValueError("\n".join(errors))

    for region_page, (page_path, source, region_name) in pages.items():
        assigned_summits = [
            summit
            for summit in summits
            if assignments.get(summit["page"]) == region_name
        ]
        content = render_region_content(descriptions[region_page], assigned_summits)
        updated = update_page(source, content, args.check, region_page)
        if updated != source:
            page_path.write_bytes(updated.encode("utf-8"))
            print(f"Aktualisiert: {region_page}")

    if args.check:
        print(f"Regionsinhalte geprüft: {len(pages)} Seiten.")
    else:
        print(f"Regionsinhalte erzeugt: {len(pages)} Seiten.")


if __name__ == "__main__":
    main()
