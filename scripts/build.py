"""Baut alle erzeugten Teile der Website aus den Daten in data/.

    python scripts/build.py          Seiten, Links, Metadaten und Sitemap erzeugen
    python scripts/build.py --check  nur prüfen, ob alles aktuell ist

Bei fehlerhaften Daten bricht der Lauf ab, ohne Dateien zu ändern.
"""
import argparse
import datetime
import hashlib
import html
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://bahnberge.de"
SITE_NAME = "Bahnberge.de"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
# Merkt sich je Seite Inhaltsstand und Änderungsdatum für die Sitemap
LASTMOD_FILE = "scripts/lastmod.json"
SUMMIT_FIELDS = (
    "name", "page", "elevation", "station", "region", "mountainRange",
    "difficulty", "distance", "travel", "tour", "tourLink", "gallery", "coordinates",
)
DIFFICULTIES = ("blau", "rot", "schwarz")
UNKNOWN_ELEVATION_GAIN = " · Höhenmeter im Aufstieg: nicht angegeben"
NEARBY_COUNT = 3

JS_TOKEN = re.compile(
    r'("(?:[^"\\]|\\.)*")|//[^\n]*|/\*.*?\*/|([A-Za-z_]\w*)(?=\s*:)', re.DOTALL
)
TRAILING_COMMA = re.compile(r'("(?:[^"\\]|\\.)*")|,(?=\s*[\]}])')
NOINDEX = re.compile(r'<meta\s+name="robots"\s+content="[^"]*noindex')
TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
DESCRIPTION = re.compile(r'<meta name="description" content="([^"]*)">')
CANONICAL = re.compile(r'<link rel="canonical" href="[^"]*">')
VIEWPORT = re.compile(r'([ \t]*)<meta name="viewport"[^>]*>\n')
OVERVIEW_LIST = re.compile(r'(<ol class="region-list[^"]*"[^>]*>).*?</ol>', re.DOTALL)
BACK_TO_MAP = '<a href="./">← Zurück zur Karte</a>'


class BuildError(Exception):
    pass


# Daten laden und prüfen

def parse_js_data(source, name):
    """Liest `window.BahnbergeData.<name> = ...;` aus einer Datendatei."""
    match = re.search(rf"window\.BahnbergeData\.{name}\s*=\s*", source)
    if not match:
        raise BuildError(f"window.BahnbergeData.{name} nicht gefunden.")
    text = JS_TOKEN.sub(
        lambda token: token.group(1) or (f'"{token.group(2)}"' if token.group(2) else ""),
        source[match.end():],
    )
    text = TRAILING_COMMA.sub(lambda token: token.group(1) or "", text)
    try:
        return json.JSONDecoder().raw_decode(text.lstrip())[0]
    except json.JSONDecodeError as error:
        raise BuildError(f"window.BahnbergeData.{name} ist fehlerhaft: {error}") from error


def load_data(root=ROOT):
    def read(file_name):
        return (root / "data" / file_name).read_text(encoding="utf-8")

    summits = read("summits.js")
    stations = read("Zielbahnhöfe.js")
    return {
        "summits": parse_js_data(summits, "summits"),
        "slideshows": parse_js_data(summits, "slideshowImages"),
        "travel_times": parse_js_data(summits, "mountainRangeTravelTimes"),
        "points": parse_js_data(stations, "points"),
        "other_stations": parse_js_data(stations, "otherStations"),
        "regions": parse_js_data(read("mountainRegions.js"), "mountainRegions"),
        "lines": parse_js_data(read("Bahnlinien.js"), "lines"),
        "hikes": parse_js_data(read("hikes.js"), "hikes"),
        "descriptions": json.loads(read("regionDescriptions.json")),
    }


def validate(data):
    errors = []
    stations = {station["name"]: station for station in data["points"] + data["other_stations"]}
    region_names = {region["name"] for region in data["regions"]}
    point_pages = {point["page"] for point in data["points"]}
    seen_pages = set()

    for summit in data["summits"]:
        label = summit.get("name") or summit.get("page") or "Gipfel ohne Namen"
        missing = [field for field in SUMMIT_FIELDS if not summit.get(field)]
        if missing:
            errors.append(f"{label}: Angaben fehlen: {', '.join(missing)}")
            continue
        if not re.fullmatch(r"[a-z0-9-]+\.html", summit["page"]):
            errors.append(f"{label}: ungültiger Seitenname „{summit['page']}“")
        if summit["page"] in seen_pages:
            errors.append(f"{label}: Seite „{summit['page']}“ ist doppelt vergeben")
        seen_pages.add(summit["page"])
        station = stations.get(summit["station"])
        if not station:
            errors.append(f"{label}: unbekannter Bahnhof „{summit['station']}“")
        elif not station.get("db"):
            errors.append(f"{label}: Bahnhof „{summit['station']}“ hat keine DB-Angaben")
        if summit["region"] not in region_names:
            errors.append(f"{label}: unbekannte Wanderregion „{summit['region']}“")
        if summit["mountainRange"] not in data["travel_times"]:
            errors.append(f"{label}: keine Anreisedauer für „{summit['mountainRange']}“")
        if summit["difficulty"] not in DIFFICULTIES:
            errors.append(f"{label}: unbekannte Schwierigkeit „{summit['difficulty']}“")
        if summit["gallery"] not in data["slideshows"]:
            errors.append(f"{label}: unbekannte Galerie „{summit['gallery']}“")
        link = urlsplit(summit["tourLink"])
        if link.scheme not in ("http", "https") or not link.netloc:
            errors.append(f"{label}: ungültiger Tourenlink „{summit['tourLink']}“")

    for region in data["regions"]:
        if set(data["descriptions"].get(region["page"], {})) != {"page", "overview"}:
            errors.append(f"{region['name']}: Beschreibungen in regionDescriptions.json fehlen")
        if region["railwayPage"] not in point_pages:
            errors.append(f"{region['name']}: unbekannte Bahnhofsseite „{region['railwayPage']}“")
    for page in set(data["descriptions"]) - {region["page"] for region in data["regions"]}:
        errors.append(f"Beschreibung ohne Region: {page}")
    for line in data["lines"]:
        if line["page"] not in point_pages:
            errors.append(f"{line['name']}: unbekannte Bahnhofsseite „{line['page']}“")
    return errors


# HTML-Bausteine

def text(value):
    return html.escape(value, quote=False)


def attr(value):
    return html.escape(value, quote=True)


def link(page, label):
    return f'<a href="{attr(page)}">{text(label)}</a>'


def german_key(value):
    return value.casefold().translate(str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss"}))


def shorten(value, limit=160):
    if len(value) <= limit:
        return value
    return value[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.–") + " …"


def is_indexable(source):
    return not NOINDEX.search(source)


def replace_block(source, marker, lines, anchor, page_name, indent="    "):
    """Setzt den markierten Block vor die Ankerzeile; ohne Inhalt wird er entfernt."""
    start, end = f"<!-- {marker}:start -->", f"<!-- {marker}:end -->"
    source = re.sub(rf"[ \t]*{start}.*?{end}\n", "", source, flags=re.DOTALL)
    if not lines:
        return source
    index = source.find(anchor)
    if index == -1:
        raise BuildError(f"{page_name}: „{anchor}“ fehlt.")
    line_start = source.rfind("\n", 0, index) + 1
    block = "".join(f"{indent}{line}\n" for line in [start, *lines, end])
    return source[:line_start] + block + source[line_start:]


def replace_overview(source, lines, page_name):
    if not OVERVIEW_LIST.search(source):
        raise BuildError(f"{page_name}: Liste mit class=\"region-list\" fehlt.")
    body = "".join(f"      {line}\n" for line in lines)
    return OVERVIEW_LIST.sub(lambda match: f"{match.group(1)}\n{body}    </ol>", source, count=1)


def set_head(source, title=None, description=None, canonical=None):
    if title is not None:
        source = TITLE.sub(lambda _: f"<title>{text(title)}</title>", source, count=1)
    if canonical is not None:
        tag = f'<link rel="canonical" href="{attr(canonical)}">'
        if CANONICAL.search(source):
            source = CANONICAL.sub(lambda _: tag, source, count=1)
        else:
            source = re.sub(r"([ \t]*)<title>", lambda m: f"{m.group(1)}{tag}\n{m.group(1)}<title>", source, count=1)
    if description is not None:
        tag = f'<meta name="description" content="{attr(description)}">'
        if DESCRIPTION.search(source):
            source = DESCRIPTION.sub(lambda _: tag, source, count=1)
        else:
            source = VIEWPORT.sub(lambda m: f"{m.group(0)}{m.group(1)}{tag}\n", source, count=1)
    return source


def absolute_url(target):
    return f"{SITE_URL}/" if target in ("./", "index.html") else f"{SITE_URL}/{target}"


def breadcrumbs(trail):
    """Sichtbarer Seitenpfad aus (Ziel, Name); der letzte Eintrag ist die aktuelle Seite."""
    return [
        '<nav class="breadcrumbs" aria-label="Seitenpfad">',
        "  <ol>",
        *(f"    <li>{link(target, label)}</li>" for target, label in trail[:-1]),
        f'    <li aria-current="page">{text(trail[-1][1])}</li>',
        "  </ol>",
        "</nav>",
    ]


def breadcrumb_data(trail):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": label, "item": absolute_url(target)}
            for position, (target, label) in enumerate(trail, 1)
        ],
    }


def open_graph(title, description, url):
    """Angaben für die Vorschaukarte, wenn jemand den Link teilt."""
    values = (
        ("type", "website"), ("site_name", SITE_NAME), ("locale", "de_DE"),
        ("title", title), ("description", description), ("url", url),
    )
    return [f'<meta property="og:{key}" content="{attr(value)}">' for key, value in values]


def structured_data(values):
    payload = json.dumps({"@context": "https://schema.org", **values}, ensure_ascii=False)
    payload = payload.replace("<", "\\u003c")
    return [f'<script type="application/ld+json">{payload}</script>']


def nearby_summits(summit, summits):
    """Ziele vom selben Bahnhof zuerst, danach die nächstgelegenen."""
    latitude, longitude = summit["coordinates"]
    scale = math.cos(math.radians(latitude))

    def rank(other):
        distance = math.hypot(other["coordinates"][0] - latitude, (other["coordinates"][1] - longitude) * scale)
        return other["station"] != summit["station"], distance

    return sorted((other for other in summits if other["page"] != summit["page"]), key=rank)[:NEARBY_COUNT]


# Seitentypen

def render_summit_page(summit, data, station, region_page, trail):
    name, station_name = summit["name"], summit["station"]
    page_id = summit["page"].removesuffix(".html")
    plan = f"planung.html?gipfel={page_id}&art="
    images = data["slideshows"][summit["gallery"]]
    facts = (
        ("Höhe", summit["elevation"], ""),
        ("Weglänge", summit["distance"].removesuffix(UNKNOWN_ELEVATION_GAIN), ""),
        ("Schwierigkeit", summit["difficulty"], f' class="difficulty difficulty-{summit["difficulty"]}"'),
        ("Zielbahnhof", station_name, ""),
        ("Gebirgsregion", summit["mountainRange"], ""),
    )
    fact_items = "\n".join(
        f"          <li><span>{label}</span><strong{css}>{text(value)}</strong></li>"
        for label, value, css in facts
    )
    links = []
    if station.get("page"):
        links.append(f"      <p><span>Zielbahnhof:</span> {link(station['page'], station_name)}</p>")
    links.append(f"      <p><span>Wanderregion:</span> {link(region_page, summit['region'])}</p>")
    nearby = " · ".join(link(other["page"], other["name"]) for other in nearby_summits(summit, data["summits"]))
    if nearby:
        links.append(f'      <p class="summit-nearby"><span>Weitere Ziele in der Nähe:</span> {nearby}</p>')
    related = "\n".join(links)
    crumbs = "\n".join(f"    {line}" for line in breadcrumbs(trail))
    travel_time = data["travel_times"][summit["mountainRange"]]

    return f"""<!doctype html>
<!-- Erzeugt von scripts/build.py aus data/summits.js. Änderungen hier werden überschrieben. -->
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f6f5f0">
  <title></title>
  <link rel="stylesheet" href="gipfelseite.css">
  <script defer src="language.js"></script>
</head>
<body>
  <main class="summit-page" data-summit="{page_id}">
{crumbs}
    <h1 class="summit-title">{text(name)}</h1>
    <div class="quadrants">
      <section class="quadrant facts-quadrant" aria-labelledby="facts-title">
        <h2 id="facts-title">Auf einen Blick</h2>
        <ul class="facts-list">
{fact_items}
        </ul>
      </section>
      <section class="quadrant gallery-quadrant" aria-labelledby="gallery-title">
        <h2 id="gallery-title">Impressionen</h2>
        <div class="slideshow" data-slideshow data-name="{attr(name)}" data-images="{attr(' '.join(images))}">
          <img class="slide-image" src="{attr(images[0])}" alt="{attr(f'Ansicht 1 von {len(images)}: {name}')}">
        </div>
      </section>
      <section class="quadrant travel-quadrant" aria-labelledby="travel-title">
        <h2 id="travel-title">Anreise</h2>
        <p>{text(summit["travel"])}</p>
        <p class="travel-duration">Ungefähre Anreisedauer ab München Hauptbahnhof (Orientierungswert): {text(travel_time)}</p>
        <a class="plan-link" data-plan="anreise" href="{attr(plan + "anreise")}">Anreise planen <span aria-hidden="true">↗</span></a>
      </section>
      <section class="quadrant tour-quadrant" aria-labelledby="tour-title">
        <h2 id="tour-title">Tour</h2>
        <p>{text(summit["tour"])}</p>
        <a class="plan-link" data-tour-details href="{attr(summit["tourLink"])}" target="_blank" rel="noopener noreferrer">Details <span aria-hidden="true">↗</span></a> <a class="plan-link" data-plan="tour" href="{attr(plan + "tour")}">Tour planen <span aria-hidden="true">↗</span></a>
      </section>
    </div>
    <p class="sample-note">Entfernungen und Tourangaben sind beispielhafte Orientierungswerte. Bitte Route, Bedingungen und aktuelle Hinweise vor einer Tour selbst prüfen.</p>
    <nav class="summit-links" aria-label="Weitere Seiten">
{related}
    </nav>
  </main>
  <script src="gipfelseite.js"></script>
</body>
</html>
"""


def summit_meta(summit):
    length = summit["distance"].split(" · ")[0]
    if length.startswith("Je "):
        length = "j" + length[1:]
    return (
        f"{summit['name']} ({summit['elevation']}): Wanderung mit dem Zug",
        shorten(
            f"{summit['name']} ({summit['elevation']}) mit dem Zug ab München: "
            f"Zielbahnhof {summit['station']}, {length}, Schwierigkeit {summit['difficulty']}."
        ),
    )


def region_content(region, description, summits):
    if summits:
        items = [f"    <li>{link(summit['page'], summit['name'])}</li>" for summit in summits]
        listing = ['  <ul class="region-summit-list">', *items, "  </ul>"]
    else:
        listing = ['  <p class="region-empty">Für diese Region sind derzeit keine Gipfelseiten zugeordnet.</p>']
    return [
        '<section class="region-content" aria-labelledby="region-content-title">',
        f'  <p class="region-description">{html.escape(description)}</p>',
        '  <h2 id="region-content-title">Gipfel und Ziele in der Region</h2>',
        *listing,
        "</section>",
    ]


def station_links(summits, regions, hikes):
    groups = (
        ("Gipfel ab diesem Bahnhof", summits),
        ("Wanderregionen an dieser Bahnlinie", regions),
        ("Wanderungen von Bahnhof zu Bahnhof", hikes),
    )
    return link_groups("station-links", "Weitere Seiten", groups)


def link_groups(css_class, label, groups):
    """Überschriften mit Linklisten; leere Gruppen entfallen."""
    if not any(items for _, items in groups):
        return []
    lines = [f'<nav class="{css_class}" aria-label="{label}">']
    for title, items in groups:
        if items:
            lines += [f"  <h2>{title}</h2>", "  <ul>"]
            lines += [f"    <li>{link(page, label)}</li>" for page, label in items]
            lines.append("  </ul>")
    lines.append("</nav>")
    return lines


def home_links(data):
    def listing(items):
        return sorted(((item["page"], item["name"]) for item in items), key=lambda item: german_key(item[1]))

    groups = (
        ("Wanderregionen", listing(data["regions"])),
        ("Ausgewählte Gipfel", listing(summit for summit in data["summits"] if summit.get("featured"))),
    )
    return link_groups("home-links", "Regionen und Gipfel", groups)


def station_meta(name, summits, regions):
    start = f"Mit dem Zug von München nach {name}"
    if len(summits) > 1:
        examples = [label for _, label in summits[:3]]
        listed = ", ".join(examples[:-1]) + " und " + examples[-1]
        description = f"{start}: {len(summits)} Ziele ab dem Bahnhof, z. B. {listed}."
    elif summits:
        description = f"{start}: Wanderziel ab dem Bahnhof ist {summits[0][1]}."
    elif regions:
        description = f"{start}: Wanderregionen an der Bahnlinie sind {', '.join(label for _, label in regions)}."
    else:
        description = f"{start} zum Wandern."
    return f"Wandern ab {name}: Touren mit dem Zug", shorten(description)


def overview_regions(data):
    lines = []
    for region in sorted(
        data["regions"],
        key=lambda item: (item["travelTimes"]["Hauptbahnhof"], german_key(item["name"])),
    ):
        lines += [
            '<li class="region-item">',
            f"  <h2>{link(region['page'], region['name'])}</h2>",
            f"  <p>{text(data['descriptions'][region['page']]['overview'])}</p>",
            f'  <p class="region-travel-time">Anreise ab München Hbf: {region["travelTimes"]["Hauptbahnhof"]} Minuten</p>',
            "</li>",
        ]
    return lines


def overview_lines(data):
    lines = []
    for line in sorted(
        data["lines"],
        key=lambda item: (item["travelTimes"]["Hauptbahnhof"], german_key(item["name"])),
    ):
        label = re.sub(r"^(Bahnverbindung|Verbindung)\s+", "", line["name"])
        lines += [
            f'<li class="region-item railway-item" style="--railway-color: {attr(line["color"])};">',
            f"  <h2>{link(line['page'], label)}</h2>",
            f'  <p class="region-travel-time">Anreise ab München Hbf: {line["travelTimes"]["Hauptbahnhof"]} Minuten</p>',
            "</li>",
        ]
    return lines


# Gesamtlauf

def build(data, sources):
    """Erzeugt aus Daten und vorhandenen HTML-Dateien den Sollzustand aller Seiten."""
    errors = validate(data)
    if errors:
        raise BuildError("\n".join(errors))

    pages = {name: source.replace('href="index.html"', 'href="./"') for name, source in sources.items()}
    meta = {}
    trails = {}
    region_trail = [("./", "Karte"), ("wanderregionen.html", "Wanderregionen")]
    summit_pages = {summit["page"] for summit in data["summits"]}
    for name, source in pages.items():
        if "data-summit=" in source and name not in summit_pages:
            errors.append(f"{name}: Gipfelseite ohne Eintrag in data/summits.js")
    for region in data["regions"]:
        source = pages.get(region["page"], "")
        heading = re.search(r"<h1[^>]*>(.*?)</h1>", source, re.DOTALL)
        if not heading or html.unescape(heading.group(1)).strip() != region["name"]:
            errors.append(f"{region['page']}: Seite fehlt oder <h1> ist nicht „{region['name']}“")
    for point in data["points"]:
        if point["page"] not in pages:
            errors.append(f"{point['name']}: Seite „{point['page']}“ fehlt")
    if errors:
        raise BuildError("\n".join(errors))

    stations = {station["name"]: station for station in data["points"] + data["other_stations"]}
    region_pages = {region["name"]: region["page"] for region in data["regions"]}
    for summit in data["summits"]:
        region_page = region_pages[summit["region"]]
        trails[summit["page"]] = [*region_trail, (region_page, summit["region"]), (summit["page"], summit["name"])]
        pages[summit["page"]] = render_summit_page(
            summit, data, stations[summit["station"]], region_page, trails[summit["page"]]
        )
        meta[summit["page"]] = summit_meta(summit)

    for region in data["regions"]:
        page = region["page"]
        description = data["descriptions"][page]["page"]
        assigned = [summit for summit in data["summits"] if summit["region"] == region["name"]]
        pages[page] = replace_block(
            pages[page], "region-content", region_content(region, description, assigned), "</main>", page
        )
        trails[page] = [*region_trail, (page, region["name"])]
        pages[page] = replace_block(
            pages[page], "breadcrumbs", breadcrumbs(trails[page]), '<section class="region-intro">', page
        )
        meta[page] = (f"{region['name']}: Wandern mit dem Zug ab München", shorten(description))

    hikes = []
    for hike in data["hikes"]:
        endpoints = re.fullmatch(r"Wanderung (.+?) – (.+)", hike["name"])
        if not endpoints:
            raise BuildError(f"Wanderung „{hike['name']}“ braucht das Format „Wanderung A – B“")
        if hike["page"] not in pages:
            raise BuildError(f"{hike['name']}: Seite „{hike['page']}“ fehlt")
        if is_indexable(pages[hike["page"]]):
            hikes.append((endpoints.groups(), hike["page"]))

    for point in data["points"]:
        station, page = point["name"], point["page"]
        summits = sorted(
            ((summit["page"], summit["name"]) for summit in data["summits"] if summit["station"] == station),
            key=lambda item: german_key(item[1]),
        )
        regions = sorted(
            ((region["page"], region["name"]) for region in data["regions"] if region["railwayPage"] == page),
            key=lambda item: german_key(item[1]),
        )
        station_hikes = [(target, f"{a} – {b}") for (a, b), target in hikes if station in (a, b)]
        pages[page] = replace_block(
            pages[page], "internal-links", station_links(summits, regions, station_hikes), BACK_TO_MAP, page
        )
        trails[page] = [("./", "Karte"), ("bahnlinien.html", "Bahnlinien"), (page, station)]
        pages[page] = replace_block(
            pages[page], "breadcrumbs", breadcrumbs(trails[page]), '<p class="eyebrow">', page
        )
        meta[page] = station_meta(station, summits, regions)

    structured = {page: breadcrumb_data(trail) for page, trail in trails.items()}
    structured["index.html"] = {"@type": "WebSite", "name": SITE_NAME, "url": absolute_url("./")}
    for page, values in structured.items():
        pages[page] = replace_block(
            pages[page], "structured-data", structured_data(values), "</head>", page, indent="  "
        )

    pages["wanderregionen.html"] = replace_overview(
        pages["wanderregionen.html"], overview_regions(data), "wanderregionen.html"
    )
    pages["bahnlinien.html"] = replace_overview(
        pages["bahnlinien.html"], overview_lines(data), "bahnlinien.html"
    )
    pages["index.html"] = replace_block(
        pages["index.html"], "home-links", home_links(data), '<section class="info-section"', "index.html"
    )

    titles = {}
    for name, source in pages.items():
        if not is_indexable(source):
            continue
        title, description = meta.get(name, (None, None))
        pages[name] = source = set_head(source, title, description, absolute_url(name))
        found, described = TITLE.search(source), DESCRIPTION.search(source)
        if not found or not found.group(1).strip() or not described:
            errors.append(f"{name}: Titel oder Beschreibung fehlt")
        elif found.group(1) in titles:
            errors.append(f"{name}: gleicher Titel wie {titles[found.group(1)]}")
        else:
            titles[found.group(1)] = name
            preview = open_graph(
                html.unescape(found.group(1).strip()), html.unescape(described.group(1)), absolute_url(name)
            )
            pages[name] = replace_block(source, "open-graph", preview, "</head>", name, indent="  ")
    if errors:
        raise BuildError("\n".join(errors))
    return pages


def update_lastmod(pages, previous, today):
    """Das Datum einer Seite bleibt erhalten, solange sich ihr Inhalt nicht ändert."""
    state = {}
    for name in sorted(pages):
        if not is_indexable(pages[name]):
            continue
        digest = hashlib.sha256(pages[name].encode("utf-8")).hexdigest()
        old = previous.get(name, {})
        state[name] = {"hash": digest, "date": old["date"] if old.get("hash") == digest else today}
    return state


def render_sitemap(lastmod):
    ElementTree.register_namespace("", SITEMAP_NAMESPACE)
    urlset = ElementTree.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    for name, entry in lastmod.items():
        url = ElementTree.SubElement(urlset, f"{{{SITEMAP_NAMESPACE}}}url")
        ElementTree.SubElement(url, f"{{{SITEMAP_NAMESPACE}}}loc").text = absolute_url(name)
        ElementTree.SubElement(url, f"{{{SITEMAP_NAMESPACE}}}lastmod").text = entry["date"]
    ElementTree.indent(urlset, space="  ")
    return ElementTree.tostring(urlset, encoding="utf-8", xml_declaration=True).decode("utf-8")


def read_normalized(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def main():
    parser = argparse.ArgumentParser(description="Baut die erzeugten Teile der Website.")
    parser.add_argument("--check", action="store_true", help="Nur prüfen, ob alles aktuell ist.")
    args = parser.parse_args()

    originals = {path.name: read_normalized(path) for path in ROOT.glob("*.html")}
    for file_name in ("sitemap.xml", LASTMOD_FILE):
        if (ROOT / file_name).exists():
            originals[file_name] = read_normalized(ROOT / file_name)

    try:
        pages = build(load_data(), {name: source for name, (source, _) in originals.items() if name.endswith(".html")})
    except BuildError as error:
        sys.exit(f"Build abgebrochen:\n{error}")
    page_count = len(pages)
    previous = json.loads(originals.get(LASTMOD_FILE, ("{}", "\n"))[0])
    lastmod = update_lastmod(pages, previous, datetime.date.today().isoformat())
    pages["sitemap.xml"] = render_sitemap(lastmod)
    pages[LASTMOD_FILE] = json.dumps(lastmod, indent=2, ensure_ascii=False) + "\n"

    changed = sorted(name for name, content in pages.items() if originals.get(name, (None,))[0] != content)
    if args.check:
        if changed:
            sys.exit(f"Nicht aktuell (bitte python scripts/build.py ausführen): {', '.join(changed)}")
        print(f"Alles aktuell: {page_count} Seiten.")
        return
    for name in changed:
        newline = originals.get(name, (None, "\n"))[1]
        (ROOT / name).write_bytes(pages[name].replace("\n", newline).encode("utf-8"))
    print(f"Fertig: {len(changed)} von {len(pages)} Dateien aktualisiert.")


if __name__ == "__main__":
    main()
