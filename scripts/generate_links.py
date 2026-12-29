import argparse
import html
import re

from generate_region_content import (
    ROOT,
    extract_region_assignments,
    extract_summits,
    find_region_pages,
    read_source,
)
from generate_sitemap import is_indexable
from generate_summit_content import ENTRY_PATTERN, PAGE_PATTERN


SUMMIT_DATA_PATH = ROOT / "data" / "gipfelseite.js"
STATIONS_PATH = ROOT / "data" / "Zielbahnhöfe.js"
REGIONS_PATH = ROOT / "data" / "mountainRegions.js"
HIKES_PATH = ROOT / "data" / "hikes.js"
# Die Gipfeldaten verwenden für einzelne Bahnhöfe eine Kurzform.
STATION_ALIASES = {"Kochel": "Kochel am See"}
START_MARKER = "<!-- internal-links:start -->"
END_MARKER = "<!-- internal-links:end -->"
BLOCK_PATTERN = re.compile(rf"[ \t]*{START_MARKER}.*?{END_MARKER}\r?\n", re.DOTALL)
BACK_LINK = '<a href="index.html">← Zurück zur Karte</a>'


def extract_summit_stations(source):
    start = source.find("  const summits = {")
    end = source.find("\n  };", start)
    if start == -1 or end == -1:
        raise ValueError(f"Gipfeldaten in {SUMMIT_DATA_PATH.name} nicht gefunden.")

    section = source[start:end]
    entries = list(ENTRY_PATTERN.finditer(section))
    stations = {}
    for index, entry in enumerate(entries):
        key = entry.group("quoted") or entry.group("plain")
        entry_end = entries[index + 1].start() if index + 1 < len(entries) else len(section)
        match = re.compile(r'\bstation:\s*"([^"]+)"').search(section, entry.end(), entry_end)
        if not match:
            raise ValueError(f"Zielbahnhof für {key} fehlt.")
        stations[key] = match.group(1)
    return stations


def extract_stations(source):
    return dict(
        re.findall(
            r'name:\s*"([^"]+)",\s*coordinates:\s*\[[^\]]*\],\s*page:\s*"([^"]+\.html)"',
            source,
        )
    )


def extract_line_regions(source):
    pairs = re.findall(r'railwayPage:\s*"([^"]+)",\s*page:\s*"([^"]+)"', source)
    if len(pairs) != source.count("railwayPage:"):
        raise ValueError(f"Bahnlinien der Regionen in {REGIONS_PATH.name} unvollständig.")
    return set(pairs)


def extract_hikes(source):
    return re.findall(
        r'name:\s*"Wanderung ([^"]+?) – ([^"]+)".*?page:\s*"([^"]+\.html)"',
        source,
        re.DOTALL,
    )


def render_link(page, label):
    return f'<a href="{html.escape(page, quote=True)}">{html.escape(label)}</a>'


def render_summit_links(station, station_page, region, region_page):
    lines = ['<nav class="summit-links" aria-label="Weitere Seiten">']
    if station_page:
        lines.append(f"  <p><span>Zielbahnhof:</span> {render_link(station_page, station)}</p>")
    lines.append(f"  <p><span>Wanderregion:</span> {render_link(region_page, region)}</p>")
    lines.append("</nav>")
    return lines


def render_station_links(summits, regions, hikes):
    groups = [
        ("Gipfel ab diesem Bahnhof", summits),
        ("Wanderregionen an dieser Bahnlinie", regions),
        ("Wanderungen von Bahnhof zu Bahnhof", hikes),
    ]
    if not any(links for _, links in groups):
        return []

    lines = ['<nav class="station-links" aria-label="Weitere Seiten">']
    for title, links in groups:
        if links:
            lines.append(f"  <h2>{title}</h2>")
            lines.append("  <ul>")
            lines.extend(f"    <li>{render_link(page, label)}</li>" for page, label in links)
            lines.append("  </ul>")
    lines.append("</nav>")
    return lines


def update_block(source, lines, anchor, page_name):
    """Setzt den Linkblock vor die Zeile mit dem Anker; ohne Inhalt wird er entfernt."""
    source = BLOCK_PATTERN.sub("", source)
    if not lines:
        return source
    index = source.find(anchor)
    if index == -1:
        raise ValueError(f"{anchor} fehlt in {page_name}.")
    newline = "\r\n" if "\r\n" in source else "\n"
    line_start = source.rfind("\n", 0, index) + 1
    block = "".join(f"    {line}{newline}" for line in [START_MARKER, *lines, END_MARKER])
    return source[:line_start] + block + source[line_start:]


def build_blocks():
    summit_names = {summit["page"]: summit["name"] for summit in extract_summits()}
    assignments = extract_region_assignments()
    region_pages = {name: page for page, (_, _, name) in find_region_pages().items()}
    stations = extract_stations(STATIONS_PATH.read_text(encoding="utf-8"))
    summit_stations = extract_summit_stations(SUMMIT_DATA_PATH.read_text(encoding="utf-8"))
    line_regions = extract_line_regions(REGIONS_PATH.read_text(encoding="utf-8"))
    hikes = extract_hikes(HIKES_PATH.read_text(encoding="utf-8"))

    blocks = {}
    summits_by_station = {}
    for path in ROOT.glob("*.html"):
        match = PAGE_PATTERN.search(read_source(path))
        if not match:
            continue
        station = summit_stations[match.group(1)]
        station = STATION_ALIASES.get(station, station)
        station_page = stations.get(station)
        region = assignments[path.name]
        blocks[path.name] = (
            render_summit_links(station, station_page, region, region_pages[region]),
            "</main>",
        )
        if station_page:
            summits_by_station.setdefault(station_page, []).append(
                (path.name, summit_names[path.name])
            )

    for station, station_page in stations.items():
        summits = sorted(summits_by_station.get(station_page, []), key=lambda item: item[1])
        regions = sorted(
            (
                (page, name)
                for name, page in region_pages.items()
                if (station_page, page) in line_regions
            ),
            key=lambda item: item[1],
        )
        station_hikes = [
            (page, f"{start} – {end}")
            for start, end, page in hikes
            if station in (start, end) and is_indexable(read_source(ROOT / page))
        ]
        blocks[station_page] = (
            render_station_links(summits, regions, station_hikes),
            BACK_LINK,
        )
    return blocks


def main():
    parser = argparse.ArgumentParser(description="Erzeugt Links zwischen Gipfel-, Bahnhofs- und Regionsseiten.")
    parser.add_argument("--check", action="store_true", help="Prüft die generierten HTML-Seiten.")
    args = parser.parse_args()

    blocks = build_blocks()
    updates = []
    for page_name, (lines, anchor) in blocks.items():
        path = ROOT / page_name
        source = read_source(path)
        updated = update_block(source, lines, anchor, page_name)
        if updated != source:
            updates.append((path, updated))

    if args.check and updates:
        raise ValueError(
            "Interne Links nicht aktuell: "
            + ", ".join(path.name for path, _ in updates)
            + ". Bitte python scripts/generate_links.py ausführen."
        )
    for path, updated in updates:
        path.write_bytes(updated.encode("utf-8"))
        print(f"Aktualisiert: {path.name}")
    print(f"Interne Links {'geprüft' if args.check else 'erzeugt'}: {len(blocks)} Seiten.")


if __name__ == "__main__":
    main()
