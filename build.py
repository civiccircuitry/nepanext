"""Builds the NEPA Next site from content/ into the repository root.

Run from the repository folder:  python build.py

NEPA Next publishes every Friday. Each Friday's edition is one small file in content/editions/
that names the week's record, its chart and its figures; the front page is built from the latest
edition. Everything else lives in its own folder under content/:

    records/    the weekly record of public decisions, one Markdown file a week
    reports/    readings at three scales: the United States, Pennsylvania, the region
    charts/     one JSON file per chart; the edition names the chart of the week
    network/    models, guides and resources for the Just development page
    notes/      field notes by the editor, when there are any

A record item may end with two plain lines, which the build takes out of the text and shows as
links under the item:
    Topics: Data centers; Energy and power costs
    Where: Luzerne County; Pennsylvania
Topics must come from TOPICS and places from PLACES below. Reports and resources use the same
names in their front matter ("topics:" and "where:").

The build checks every page before it writes anything (see check_public), and stops with a
message if a check fails, so nothing broken reaches the main branch.
"""
import datetime
import hashlib
import html
import json
import os
import re
import sys

import markdown

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE_NAME = "NEPA Next"
TAGLINE = "Public decisions in Northeastern Pennsylvania, every Friday"
BASE_URL = "https://nepanext.com/"

# The plain words readers see. Each has a short line for the top of its page.
TOPICS = {
    "Data centers": "Proposals, approvals, agreements and rules for data centers in the region and the state.",
    "Energy and power costs": "Electricity supply, the regional grid, power auctions and what customers pay.",
    "Budgets and taxes": "County, municipal and school budgets, tax rates and public spending.",
    "Development and tax breaks": "Industrial and commercial development and the tax breaks and incentives behind it.",
    "Land use and zoning": "Zoning, ordinances, land development and the hearings that decide them.",
    "Environment and water": "Air, water, waste and environmental permits.",
    "Mine lands": "Abandoned mine lands, mine drainage and their reclamation.",
    "Housing": "Housing supply, rents, blight and housing programs.",
    "Health care": "Hospitals, clinics and public health.",
    "Jobs and wages": "Employers, jobs, wages and work.",
    "Transportation": "Roads, transit, rail and freight.",
    "State government": "Bills, agencies and decisions in Harrisburg that bear on the region.",
    "Population": "Who lives in the region, how that is changing, and the numbers behind it.",
}
COUNTIES = ["Carbon County", "Columbia County", "Lackawanna County", "Luzerne County", "Monroe County",
            "Pike County", "Schuylkill County", "Susquehanna County", "Wayne County", "Wyoming County"]
PLACES = COUNTIES + ["Pennsylvania"]

# Where each county sits on the schematic map: (column, row). Roughly as the counties lie, not to scale.
GRID = {"Susquehanna County": (1, 0), "Wayne County": (2, 0), "Wyoming County": (0, 1),
        "Lackawanna County": (1, 1), "Pike County": (3, 1), "Columbia County": (0, 2),
        "Luzerne County": (1, 2), "Monroe County": (2, 2), "Schuylkill County": (0, 3),
        "Carbon County": (1, 3)}

SCALES = {
    "United States": "The national picture: federal estimates, national markets and the rules that reach every state.",
    "Pennsylvania": "The state: its counties, its agencies, and the Appalachian half where the region sits.",
    "Northeastern Pennsylvania": "The ten counties: what their own governments have decided and what it rests on.",
}
KINDS = {"Reading": "A reading sets out what one source or one body of evidence says, and where its edges are.",
         "Piece": "A piece is the editor's own argument, in his voice, and is marked as such."}
RESOURCE_TYPES = {
    "Opportunity": "Grants, comment periods and calls with a date attached.",
    "Model": "Ordinances and agreements other places in the region have passed, to read side by side.",
    "Guide": "Public guidance from agencies.",
    "From the network": "Work from organizations NEPA Next shares, credited and linked to their own pages.",
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ---------------------------------------------------------------- reading content

def read(path):
    raw = open(path, encoding="utf-8").read()
    head, _, body = raw.partition("\n---\n")
    meta = {}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body


def names(value):
    return [n.strip().rstrip(".") for n in (value or "").split(";") if n.strip()]


def md(text):
    return markdown.markdown(text, extensions=["extra", "sane_lists"])


def slugify(text, limit=60):
    text = re.sub(r"<[^>]+>", "", text).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:limit]


def as_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return datetime.date(y, m, d)


def long_date(iso):
    d = as_date(iso)
    return str(d.day) + " " + MONTHS[d.month - 1] + " " + str(d.year)


def day_date(d):
    return DAYS[d.weekday()] + " " + str(d.day) + " " + MONTHS[d.month - 1] + " " + str(d.year)


def esc(text):
    return html.escape(text, quote=True)


def need(meta, keys, what):
    for key in keys:
        if key not in meta:
            sys.exit(what + " has no '" + key + "' line in its front matter.")


def md_files(folder):
    path = os.path.join(CONTENT, folder)
    if not os.path.isdir(path):
        return []
    return [(n[:-3], os.path.join(path, n)) for n in sorted(os.listdir(path), reverse=True) if n.endswith(".md")]


def split_sections(body):
    """Splits a record's Markdown at its level two headings.

    Returns (lead, sections). Each section is a dict with kind 'item' (a heading written as
    'date | headline') or 'section' (any other heading, such as Still open or Corrections).
    """
    parts = re.split(r"^## ", body, flags=re.M)
    lead = parts[0]
    sections = []
    for part in parts[1:]:
        heading, _, text = part.partition("\n")
        heading = heading.strip()
        if " | " in heading:
            when, what = heading.split(" | ", 1)
            topics, places, kept = [], [], []
            for line in text.splitlines():
                m = re.match(r"^(Topics|Where):\s*(.+)$", line.strip())
                if m:
                    (topics if m.group(1) == "Topics" else places).extend(names(m.group(2)))
                else:
                    kept.append(line)
            sections.append({"kind": "item", "when": when.strip(), "what": what.strip(), "slug": slugify(what),
                             "text": "\n".join(kept), "topics": topics, "places": places})
        else:
            sections.append({"kind": "section", "title": heading, "text": text})
    return lead, sections


def load_records():
    out = []
    for slug, path in md_files("records"):
        meta, body = read(path)
        need(meta, ("title", "window", "date", "summary"), "Record " + slug)
        lead, sections = split_sections(body)
        out.append({"slug": slug, "meta": meta, "lead": lead, "sections": sections})
    return out


def load_notes():
    out = []
    for slug, path in md_files("notes"):
        meta, body = read(path)
        need(meta, ("title", "date", "summary"), "Note " + slug)
        out.append({"slug": slug, "meta": meta, "body": body})
    return out


def load_reports():
    out = []
    for slug, path in md_files("reports"):
        meta, body = read(path)
        need(meta, ("title", "date", "kind", "scale", "summary"), "Report " + slug)
        out.append({"slug": slug, "meta": meta, "body": body, "topics": names(meta.get("topics")),
                    "places": names(meta.get("where"))})
    out.sort(key=lambda r: r["meta"]["date"], reverse=True)
    return out


def load_resources():
    out = []
    for slug, path in md_files("network"):
        meta, body = read(path)
        need(meta, ("title", "type", "org", "link"), "Resource " + slug)
        out.append({"slug": slug, "meta": meta, "body": body, "topics": names(meta.get("topics")),
                    "places": names(meta.get("where"))})
    out.sort(key=lambda r: r["meta"].get("date", ""), reverse=True)
    return out


def load_charts():
    folder = os.path.join(CONTENT, "charts")
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            c = json.load(open(os.path.join(folder, name), encoding="utf-8"))
            for key in ("title", "date", "kind", "takeaway", "source", "source_url", "columns", "rows"):
                if key not in c:
                    sys.exit("Chart " + name + " has no '" + key + "'.")
            c["slug"] = name[:-5]
            out[c["slug"]] = c
    return out


def load_editions():
    out = []
    for slug, path in md_files("editions"):
        meta, body = read(path)
        need(meta, ("number", "date", "record", "chart", "summary"), "Edition " + slug)
        figures, kept = [], []
        for line in body.splitlines():
            m = re.match(r"^Figure:\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*$", line.strip())
            if m:
                figures.append({"value": m.group(1), "label": m.group(2), "item": m.group(3)})
            else:
                kept.append(line)
        out.append({"slug": slug, "meta": meta, "figures": figures, "text": "\n".join(kept).strip()})
    return out


# ---------------------------------------------------------------- checks

def check_tags(label, topics, places):
    problems = []
    for t in topics:
        if t not in TOPICS:
            problems.append(label + ": topic '" + t + "' is not one of: " + "; ".join(TOPICS))
    for p in places:
        if p not in PLACES:
            problems.append(label + ": place '" + p + "' is not one of: " + "; ".join(PLACES))
    return problems


def check_content(records, reports, resources, charts, editions):
    problems = []
    for r in records:
        for s in r["sections"]:
            if s["kind"] == "item":
                problems += check_tags(r["slug"] + ", '" + s["what"] + "'", s["topics"], s["places"])
    for r in reports:
        problems += check_tags("report " + r["slug"], r["topics"], r["places"])
        if r["meta"]["scale"] not in SCALES:
            problems.append("report " + r["slug"] + ": scale must be one of: " + "; ".join(SCALES))
        if r["meta"]["kind"] not in KINDS:
            problems.append("report " + r["slug"] + ": kind must be one of: " + "; ".join(KINDS))
        if r["meta"].get("chart") and r["meta"]["chart"] not in charts:
            problems.append("report " + r["slug"] + ": no chart named " + r["meta"]["chart"])
    for r in resources:
        problems += check_tags("resource " + r["slug"], r["topics"], r["places"])
        if r["meta"]["type"] not in RESOURCE_TYPES:
            problems.append("resource " + r["slug"] + ": type must be one of: " + "; ".join(RESOURCE_TYPES))
    slugs = {r["slug"]: r for r in records}
    for e in editions:
        if e["meta"]["record"] not in slugs:
            problems.append("edition " + e["slug"] + ": no record named " + e["meta"]["record"])
            continue
        if e["meta"]["chart"] not in charts:
            problems.append("edition " + e["slug"] + ": no chart named " + e["meta"]["chart"])
        if as_date(e["meta"]["date"]).weekday() != 4:
            problems.append("edition " + e["slug"] + ": editions are dated on a Friday")
        items = {s["slug"] for s in slugs[e["meta"]["record"]]["sections"] if s["kind"] == "item"}
        for f in e["figures"]:
            if f["item"] not in items:
                problems.append("edition " + e["slug"] + ": figure '" + f["value"] + "' points at no item of its "
                                "record (" + f["item"] + ")")
    return problems


# Words and names that belong to the editor's private working files and never to this site. They
# are kept as fingerprints, not as words, so this public file does not list them.
PRIVATE = {
    "9a2b53808f7e39f6a5d7dbf03dd8419693fa14f1910facc729eb3ab05c47999c",
    "415ee7e58bff52d91fb088909bba27a48d9b7e102a6b4396ba5dd59300cc39cb",
    "0b494392ddb2df5ccacd5b26525832224af40d2fa22e90bca281f9933db07df4",
    "2559b70051d2dee1d072f13bee1231bb9205ac14e28f05e5cb045f0a8ff6d47b",
    "266617b23930059297dbc3ce98e981f2564c634e016463d0e3ce24b87589a04c",
    "27859c7bb20d9ef84fdb9f1cb3f01bde6ad9b4bb17eeecbd8614e20d4ca2f3d8",
    "28f8f0abc0c65d001763e1aab56c518ebdbd5f11c36c2788672f32683dbbe321",
    "29c32a61396c69df92a4ddc19ceeb67b0044ba38b24781778fe25c78f516dcbc",
    "34e550e396f0069738cc11dbb7770623a3cda4c6bc9f58cecf4cbf6eb99a0e9e",
    "3a74eb58101dbfe3235ee82e751741b820c044b0dd75dc7c9f49c3d493de2d55",
    "3ecebe378b18cae17a4b53145aae642b2f49a9d2abb686d120035b54758c61b2",
    "4a7835a18db7f8d090b4481e83d92190893fdfc05f7042337b0b955c1292aa81",
    "53a925b3f2819f4c4033a3ab10293e272d2423d627b39ce8754eaa32a066df5f",
    "65932eb12a512ca38c3fc020fbe9f58321173ca5f29d4e256e57c1cf1ec6b118",
    "67e723465c413e67ddb36a04ed8a964cd033722e0fb5fdf76f76334e40615462",
    "6f57bfdce42e2e9a30006c67e4ba5028ac8a3ebf465c3e42fe876953008f0726",
    "73db50bd95567cbbd7f2bce7c2f3f0fbd03823560953ab47eaf44d563c3201f7",
    "87ce28233f0c360321a9a296419af212852551909f43625fa80962c333f8e30c",
    "8c3908175a49e35337fe163da5b2824dadbdd1b596812144d9693543fb09a61f",
    "8e0a7a2c2633b41b9f5640c4cdca9aeaa8d6eefb9c89653bf617bcca6e266514",
    "90a0b6ade4453e670a3ea07b4e3225f4593ae24b43d8094b3b7984654f910a8c",
    "9bc32269e1454d6b7f73e1101738541a4d197b9cd709afab231b138d8f1cd26e",
    "a861230bec2ed5f16c703be48377f22b97e6c335db752edde0b73e38e32e6e82",
    "ab877737b6081bd1adaf7cae0f5d18f34c5a8523e399bd672e0f80de2b95a502",
    "beaee169153073925b40e042c7b84985949ce4f11a65e98601fae74c6fd0f6ae",
    "cd0c6df0aefc601b4e28c49d6e5c58c070d259881b309848c20093278509d712",
    "cf23fb14950a6a6f802e8fb85c403a97f45a8a032f98e9476d8ae93f89151048",
    "dba9b1ccfc07aff48c9c0f43cfb9cd57225d24212f0613d3a1ffb5ba03c1ffcd",
    "ea9dd490a53b9188f2cd7d3fe8589199af254115cc24451d1c8351de6864dc1d",
    "ebd3b3b2f8069ff0b67117317361bf0fbaeae0136153b68e4c5c159a44000168",
    "fa59de286951011f394f301408c7df8202fd142cbebc74d08ce4896bc4feb52c",
    "fee55cd5f5f61b86efd7cb08d42e4baaba5eb13d3bee97910845c2ffdb3cbac0",
}
PRIVATE_PATTERNS = [r"\b(?:CL|SP)-\d{4}\b", r"[A-Za-z]:\\"]


def fingerprints(text):
    words = re.findall(r"[a-z0-9_]+", text.lower())
    grams = set()
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            grams.add(" ".join(words[i:i + n]))
    return {hashlib.sha256(g.encode("utf-8")).hexdigest() for g in grams}


def check_public(pages):
    """Every built file, before anything is written: no private terms, no long dashes."""
    problems = []
    for rel, text in pages.items():
        visible = html.unescape(re.sub(r"<[^>]+>", " ", text))
        if fingerprints(visible) & PRIVATE:
            problems.append(rel + ": a private working term appears in the page text.")
        for pat in PRIVATE_PATTERNS:
            if re.search(pat, visible):
                problems.append(rel + ": an internal identifier appears (" + pat + ").")
        for ch, name in ((chr(0x2014), "an em dash"), (chr(0x2013), "an en dash")):
            if ch in text:
                problems.append(rel + ": " + name + " appears; the site's style uses none.")
    return problems


# ---------------------------------------------------------------- pictures

def tile_xy(col, row, cw, ch, gap):
    return col * (cw + gap), row * (ch + gap)


def logo(size=40):
    """The mark: the ten counties as tiles, as they sit on the map, and in the open corner, next."""
    parts = []
    for col, row in GRID.values():
        x, y = tile_xy(col, row, 8.5, 8.5, 1.5)
        parts.append('<rect x="' + str(x + 0.75) + '" y="' + str(y + 0.75) + '" width="8.5" height="8.5" rx="1.6"/>')
    x, y = tile_xy(3, 3, 8.5, 8.5, 1.5)
    return ('<svg class="logo" width="' + str(size) + '" height="' + str(size) + '" viewBox="0 0 40 40" '
            'aria-hidden="true" focusable="false"><g class="tiles">' + "".join(parts) + '</g><circle class="next" cx="' +
            str(x + 5) + '" cy="' + str(y + 5) + '" r="3.6"/></svg>')


FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><style>rect{fill:#1d4f91}circle{fill:#b3741a}'
           '@media (prefers-color-scheme: dark){rect{fill:#7fb2ec}circle{fill:#e3a956}}</style>' +
           re.sub(r'<svg[^>]*>|</svg>|<g[^>]*>|</g>|class="[^"]*" ?', "", logo()) + "</svg>\n")


def short_county(p):
    return p.replace(" County", "")


def tile_map(counts, statewide, up, label, ident):
    """A schematic map of the ten counties, each tile shaded by how many items name it."""
    cw, ch, gap = 112, 70, 6
    w, h = 4 * cw + 3 * gap, 4 * ch + 3 * gap
    out = ['<svg class="tilemap" viewBox="0 0 ' + str(w) + " " + str(h) + '" role="img" aria-labelledby="' + ident +
           '-t"><title id="' + ident + '-t">' + esc(label) + "</title>"]
    for county, (col, row) in GRID.items():
        n = counts.get(county, 0)
        x, y = tile_xy(col, row, cw, ch, gap)
        shade = "t" + str(min(n, 3))
        tip = county + ": " + (str(n) + (" item" if n == 1 else " items") if n else "nothing recorded")
        tile = ('<rect class="' + shade + '" x="' + str(x) + '" y="' + str(y) + '" width="' + str(cw) + '" height="' +
                str(ch) + '" rx="6"/><text class="tn ' + shade + '" x="' + str(x + 10) + '" y="' + str(y + 24) + '">' +
                short_county(county) + '</text><text class="tc ' + shade + '" x="' + str(x + 10) + '" y="' + str(y + 56) +
                '">' + (str(n) if n else "") + "</text>")
        if n:
            out.append('<a href="' + up + "places/" + slugify(county) + '.html"><title>' + tip + "</title>" + tile + "</a>")
        else:
            out.append("<g><title>" + tip + "</title>" + tile + "</g>")
    x, y = tile_xy(3, 3, cw, ch, gap)
    tip = "Statewide: " + str(statewide) + (" item" if statewide == 1 else " items")
    out.append('<a href="' + up + 'places/pennsylvania.html"><title>' + tip + '</title><rect class="state" x="' + str(x) +
               '" y="' + str(y) + '" width="' + str(cw) + '" height="' + str(ch) + '" rx="35"/><text class="tn st" x="' +
               str(x + cw / 2) + '" y="' + str(y + 30) + '" text-anchor="middle">Statewide</text><text class="tc st" x="' +
               str(x + cw / 2) + '" y="' + str(y + 56) + '" text-anchor="middle">' + str(statewide) + "</text></a>")
    out.append("</svg>")
    listed = [short_county(c) + " " + str(counts[c]) for c in COUNTIES if counts.get(c)]
    alt = ('<p class="sr">' + esc(label) + ". " + ("; ".join(listed) + "; " if listed else "") + "statewide " +
           str(statewide) + ". Every other county: none.</p>")
    return "".join(out) + alt


def scale_glyph(scale):
    """Three rings, the region in the middle. The ring for this scale is filled."""
    which = list(SCALES).index(scale)
    rings = []
    for i, r in enumerate((15, 10, 5)):
        rings.append('<circle cx="16" cy="16" r="' + str(r) + '" class="' + ("on" if i == which else "off") + '"/>')
    return '<svg class="scale" width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">' + "".join(rings) + "</svg>"


def nice(v, decimals):
    return ("{:,." + str(decimals) + "f}").format(v)


def chart_signed_bars(c, ident, narrow=False):
    """Bars from a zero line, one color each way. On a phone the labels move above the bars."""
    data = c["data"]
    decimals = c.get("decimals", 1)
    if narrow:
        label_w, right, top, row, w = -6, 62, 4, 54, 360
    else:
        label_w, right, top, row, w = 214, 64, 8, 42, 680
    h = top + row * len(data) + 34
    lo = min(0, min(d["value"] for d in data))
    hi = max(0, max(d["value"] for d in data))
    x0, x1 = label_w + 14, w - right

    def sx(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)
    zx = sx(0)
    out = ['<svg class="chart-svg ' + ("v-narrow" if narrow else "v-wide") + '" viewBox="0 0 ' + str(w) + " " + str(h) +
           '" role="img" aria-labelledby="' + ident + '-t"><title id="' + ident + '-t">' + esc(c["title"]) + ". " +
           esc(c["takeaway"]) + "</title>"]
    by = 30 if narrow else 11
    for i, d in enumerate(data):
        y = top + i * row
        v = d["value"]
        vx = sx(v)
        cls = "pos" if v >= 0 else "neg"
        sign = "+" if v > 0 else ""
        shown = sign + nice(v, decimals) + c.get("suffix", "")
        tip = d["label"] + ": " + shown + (" (" + d["note"] + ")" if d.get("note") else "")
        out.append("<g><title>" + esc(tip) + "</title>")
        out.append('<rect class="hit" x="0" y="' + str(y) + '" width="' + str(w) + '" height="' + str(row) + '"/>')
        if narrow:
            out.append('<text class="lab" x="0" y="' + str(y + 20) + '">' + esc(d["label"]) + "</text>")
        else:
            out.append('<text class="lab" x="' + str(label_w) + '" y="' + str(y + 25) + '" text-anchor="end">' +
                       esc(d["label"]) + "</text>")
        out.append('<rect class="bar ' + cls + '" x="' + str(round(min(zx, vx), 1)) + '" y="' + str(y + by) +
                   '" width="' + str(round(max(abs(vx - zx), 1.5), 1)) + '" height="18" rx="3"/>')
        tx = vx + 7 if v >= 0 else zx + 7
        out.append('<text class="val" x="' + str(round(tx, 1)) + '" y="' + str(y + by + 14) + '">' + esc(shown) +
                   "</text>")
        out.append("</g>")
    if narrow:
        for i in range(len(data)):
            y = top + i * row + by
            out.append('<line class="zero" x1="' + str(round(zx, 1)) + '" x2="' + str(round(zx, 1)) + '" y1="' +
                       str(y - 4) + '" y2="' + str(y + 22) + '"/>')
    else:
        out.append('<line class="zero" x1="' + str(round(zx, 1)) + '" x2="' + str(round(zx, 1)) + '" y1="' + str(top) +
                   '" y2="' + str(top + row * len(data)) + '"/>')
    if narrow:
        out.append('<text class="axis" x="0" y="' + str(h - 8) + '">' + esc(c.get("axis", "")) + "</text>")
    else:
        out.append('<text class="axis" x="' + str(round(zx, 1)) + '" y="' + str(h - 8) + '" text-anchor="middle">' +
                   esc(c.get("axis", "")) + "</text>")
    out.append("</svg>")
    return "".join(out)


def chart_timeline(c, ident, narrow=False):
    """Bars at the years a source states, on a true time axis, and a range where it gives one."""
    pts, rng = c["points"], c.get("range")
    w, h = (380, 300) if narrow else (680, 330)
    left, right, top, bottom = (46, 8, 28, 42) if narrow else (58, 24, 28, 42)
    years = [p["year"] for p in pts] + ([rng["year"]] if rng else [])
    y_lo, y_hi = min(years) - 0.8, max(years) + 0.8
    vmax = c["ymax"]

    def sx(yr):
        return left + (yr - y_lo) / (y_hi - y_lo) * (w - left - right)

    def sy(v):
        return top + (1 - v / vmax) * (h - top - bottom)
    out = ['<svg class="chart-svg ' + ("v-narrow" if narrow else "v-wide") + '" viewBox="0 0 ' + str(w) + " " + str(h) +
           '" role="img" aria-labelledby="' + ident + '-t"><title id="' + ident + '-t">' + esc(c["title"]) + ". " +
           esc(c["takeaway"]) + "</title>",
           '<defs><pattern id="' + ident + '-hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(45)"><rect width="6" height="6" class="hatch-bg"/><line x1="0" y1="0" x2="0" y2="6" '
           'class="hatch"/></pattern></defs>']
    for g in c["grid"]:
        out.append('<line class="grid" x1="' + str(left) + '" x2="' + str(w - right) + '" y1="' + str(round(sy(g), 1)) +
                   '" y2="' + str(round(sy(g), 1)) + '"/><text class="axis" x="' + str(left - 8) + '" y="' +
                   str(round(sy(g) + 5, 1)) + '" text-anchor="end">' + nice(g, 0) + "</text>")
    out.append('<text class="axis" x="' + str(left - 8) + '" y="14" text-anchor="start">' + esc(c.get("axis", "")) +
               "</text>")
    bw = 18 if narrow else 26
    for p in pts:
        x = sx(p["year"])
        out.append("<g><title>" + esc(str(p["year"]) + ": " + p["label"] + " " + c.get("unit", "")) + "</title>")
        out.append('<rect class="hit" x="' + str(round(x - 24, 1)) + '" y="' + str(top) + '" width="48" height="' +
                   str(h - top - bottom) + '"/>')
        out.append('<rect class="bar pos" x="' + str(round(x - bw / 2, 1)) + '" y="' + str(round(sy(p["value"]), 1)) +
                   '" width="' + str(bw) + '" height="' + str(round(sy(0) - sy(p["value"]), 1)) + '" rx="3"/>')
        out.append('<text class="val" x="' + str(round(x, 1)) + '" y="' + str(round(sy(p["value"]) - 8, 1)) +
                   '" text-anchor="middle">' + esc(p.get("short", p["label"]) if narrow else p["label"]) + "</text>")
        out.append('<text class="axis" x="' + str(round(x, 1)) + '" y="' + str(h - bottom + 20) +
                   '" text-anchor="middle">' + str(p["year"]) + "</text></g>")
    if rng:
        x = sx(rng["year"])
        out.append("<g><title>" + esc(str(rng["year"]) + ": " + rng["label"] + " " + c.get("unit", "")) + "</title>")
        out.append('<rect class="hit" x="' + str(round(x - 24, 1)) + '" y="' + str(top) + '" width="48" height="' +
                   str(h - top - bottom) + '"/>')
        out.append('<rect class="range" fill="url(#' + ident + '-hatch)" x="' + str(round(x - bw / 2, 1)) + '" y="' +
                   str(round(sy(rng["high"]), 1)) + '" width="' + str(bw) + '" height="' +
                   str(round(sy(rng["low"]) - sy(rng["high"]), 1)) + '" rx="3"/>')
        out.append('<text class="val" x="' + str(round(x - bw / 2 - 8, 1)) + '" y="' + str(round(sy(rng["high"]) + 12, 1)) +
                   '" text-anchor="end">' + nice(rng["high"], 0) + '</text><text class="val" x="' +
                   str(round(x - bw / 2 - 8, 1)) + '" y="' + str(round(sy(rng["low"]) + 4, 1)) + '" text-anchor="end">' +
                   nice(rng["low"], 0) + "</text>")
        out.append('<text class="axis" x="' + str(round(x, 1)) + '" y="' + str(h - bottom + 20) +
                   '" text-anchor="middle">' + str(rng["year"]) + "</text></g>")
    out.append('<line class="zero" x1="' + str(left) + '" x2="' + str(w - right) + '" y1="' + str(round(sy(0), 1)) +
               '" y2="' + str(round(sy(0), 1)) + '"/>')
    out.append("</svg>")
    return "".join(out)


RENDER = {"signed-bars": chart_signed_bars, "timeline": chart_timeline}


def chart_figure(c, up, heading="h2", link=True):
    ident = "c-" + c["slug"]
    head = esc(c["title"])
    if link:
        head = '<a href="' + up + "charts/" + c["slug"] + '.html">' + head + "</a>"
    table = ("<table><thead><tr>" + "".join("<th>" + esc(x) + "</th>" for x in c["columns"]) + "</tr></thead><tbody>" +
             "".join("<tr>" + "".join("<td>" + esc(str(x)) + "</td>" for x in r) + "</tr>" for r in c["rows"]) +
             "</tbody></table>")
    return ('<figure class="chart">\n<figcaption><' + heading + ' class="chart-title">' + head + "</" + heading +
            '>\n<p class="takeaway">' + esc(c["takeaway"]) + "</p></figcaption>\n" + RENDER[c["kind"]](c, ident) + RENDER[c["kind"]](c, ident + "-n", True) +
            '\n<p class="source">Source: <a href="' + esc(c["source_url"]) + '">' + esc(c["source"]) + "</a>." +
            (" " + esc(c["note"]) if c.get("note") else "") + "</p>\n"
            "<details><summary>Show the numbers</summary>" + table + "</details>\n</figure>")


# ---------------------------------------------------------------- pages

NAV = [("records/index.html", "Records", "records"), ("reports/index.html", "Reports", "reports"),
       ("charts/index.html", "Charts", "charts"), ("development/index.html", "Just development", "development"),
       ("explore.html", "Explore", "explore"), ("about.html", "About", "about")]


def page(rel, title, body, current="", description="", notes=False, wide=False):
    depth = rel.count("/")
    up = "../" * depth
    nav = list(NAV)
    if notes:
        nav.insert(4, ("notes/index.html", "Notes", "notes"))
    links = "".join('<a href="' + up + h + '"' + (' aria-current="page"' if k == current else "") + ">" + n + "</a>"
                    for h, n, k in nav)
    links += '<a href="https://nepadata.com">NEPA Data</a>'
    full = title if title == SITE_NAME else title + " | " + SITE_NAME
    desc = esc(description or TAGLINE)
    canonical = BASE_URL + ("" if rel == "index.html" else rel)
    kind = "article" if re.match(r"^(records|reports|notes)/\d", rel) else "website"
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>""" + esc(full) + """</title>
<meta name="description" content=\"""" + desc + """\">
<link rel="canonical" href=\"""" + canonical + """\">
<meta property="og:site_name" content=\"""" + SITE_NAME + """\">
<meta property="og:type" content=\"""" + kind + """\">
<meta property="og:title" content=\"""" + esc(title) + """\">
<meta property="og:description" content=\"""" + desc + """\">
<meta property="og:url" content=\"""" + canonical + """\">
<meta name="twitter:card" content="summary">
<link rel="icon" href=\"""" + up + """favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href=\"""" + up + """style.css">
<link rel="alternate" type="application/atom+xml" title="NEPA Next" href=\"""" + up + """feed.xml">
</head>
<body class=\"""" + ("wide" if wide else "narrow") + """\">
<a class="skip" href="#main">Skip to the content</a>
<header class="mast">
  <a class="brand" href=\"""" + up + """index.html">""" + logo() + """<span class="word">NEPA <span>Next</span></span></a>
  <nav aria-label="Site">""" + links + """</nav>
</header>
<main id="main">
""" + body + """
</main>
<footer class="foot">
  <div class="foot-in">
  <p class="foot-brand">""" + logo(28) + """<span>NEPA Next publishes every Friday. """ + TAGLINE.split(",")[0] + """, with a source for every item.</span></p>
  <p>Follow by <a href=\"""" + up + """feed.xml">feed</a>. See <a href=\"""" + up + """editions/index.html">past editions</a>.
  Mistakes are corrected in place and listed on the <a href=\"""" + up + """corrections.html">corrections</a> page.
  Maps and figures for the region are at <a href="https://nepadata.com">NEPA Data</a>.</p>
  </div>
</footer>
</body>
</html>
"""


def topic_href(t, up):
    return up + "topics/" + slugify(t) + ".html"


def place_href(p, up):
    return up + "places/" + slugify(p) + ".html"


def filed_line(topics, places, up):
    bits = []
    if topics:
        bits.append("Filed under " + ", ".join('<a href="' + topic_href(t, up) + '">' + esc(t) + "</a>"
                                             for t in topics) + ".")
    if places:
        bits.append("Where: " + ", ".join('<a href="' + place_href(p, up) + '">' + esc(p) + "</a>"
                                         for p in places) + ".")
    return '<p class="filed">' + " ".join(bits) + "</p>" if bits else ""


def record_html(r, up):
    items = [s for s in r["sections"] if s["kind"] == "item"]
    toc = "".join('<li><span class="when">' + s["when"] + '</span> <a href="#' + s["slug"] + '">' + s["what"] +
                  "</a></li>" for s in items)
    out = ['<article class="record">', '<p class="kicker">The record</p>', "<h1>" + r["meta"]["title"] + "</h1>"]
    if r["lead"].strip():
        out.append(md(r["lead"]))
    out.append('<ol class="glance">' + toc + "</ol>")
    for s in r["sections"]:
        if s["kind"] == "item":
            out.append('<h2 class="item" id="' + s["slug"] + '"><span class="when">' + s["when"] +
                       '</span><span class="what">' + s["what"] + "</span></h2>")
            out.append(md(s["text"]))
            out.append(filed_line(s["topics"], s["places"], up))
        else:
            sid = slugify(s["title"])
            out.append('<h2 class="section" id="' + sid + '">' + s["title"] + "</h2>")
            out.append(md(s["text"]))
    out.append('<p class="stamp">Covers ' + r["meta"]["window"] + ". Published " + long_date(r["meta"]["date"]) +
               ".</p>")
    out.append("</article>")
    return "\n".join(x for x in out if x)


def report_html(r, charts, up):
    m = r["meta"]
    out = ['<article class="prose report">', '<p class="kicker">' + scale_glyph(m["scale"]) + "<span>" + esc(m["kind"]) +
           ", " + esc(m["scale"]) + "</span></p>", "<h1>" + esc(m["title"]) + "</h1>",
           '<p class="dek">' + esc(m["summary"]) + "</p>",
           '<p class="byline">' + ("By the editor, " if m["kind"] == "Piece" else "") + long_date(m["date"]) + ".</p>"]
    if m.get("chart"):
        out.append(chart_figure(charts[m["chart"]], up, "h2"))
    out.append(md(r["body"]))
    out.append(filed_line(r["topics"], r["places"], up))
    out.append("</article>")
    return "\n".join(out)


def index_list(entries, up):
    """entries: (when, headline, href, from line)"""
    rows = []
    for when, what, href, frm in entries:
        rows.append('<li><span class="when">' + when + '</span><span><a href="' + up + href + '">' + what +
                    '</a><span class="from">' + frm + "</span></span></li>")
    return '<ol class="glance index">' + "".join(rows) + "</ol>"


def resource_item(r, up):
    m = r["meta"]
    when = (" " + long_date(m["date"]) + "." if m.get("date") else "")
    return ('<li class="res"><h3><a href="' + esc(m["link"]) + '">' +
            esc(m["title"]) + '</a></h3><p class="res-org">' + esc(m["org"]) + "." + when + "</p>" + md(r["body"]) +
            filed_line(r["topics"], r["places"], up) + "</li>")


def counts_for(records):
    counts = {c: 0 for c in COUNTIES}
    statewide = 0
    for r in records:
        for s in r["sections"]:
            if s["kind"] != "item":
                continue
            for p in s["places"]:
                if p in counts:
                    counts[p] += 1
                elif p == "Pennsylvania":
                    statewide += 1
    return counts, statewide


def landing(edition, record, chart, reports, resources, records, up=""):
    m = edition["meta"]
    d = as_date(m["date"])
    nxt = d + datetime.timedelta(days=7)
    items = [s for s in record["sections"] if s["kind"] == "item"]
    still = [s for s in record["sections"] if s["kind"] == "section" and s["title"].lower() == "still open"]
    counts, statewide = counts_for([record])
    rhref = "records/" + record["slug"] + ".html"

    hero = ('<section class="hero">\n<div class="hero-text">\n<p class="edition">Edition ' + esc(m["number"]) + ", " +
            day_date(d) + '</p>\n<h1>What the region decided this week, and what is still open.</h1>\n<p class="lede">' +
            "NEPA Next follows public decisions in the ten counties of Northeastern Pennsylvania and the state choices "
            "that reach them. Every Friday: the week's record, with a source for every item, a chart, reports at three "
            'scales, and models for development that others in the region have tried.</p>\n<p class="actions">'
            '<a class="btn" href="' + rhref + '">Read this week\'s record</a><a class="btn quiet" href="feed.xml">'
            "Follow by feed</a></p>\n</div>\n<div class=\"hero-map\">\n" +
            tile_map(counts, statewide, up, "Where this week's items are", "hero") +
            '\n<p class="map-note">Each tile is a county, placed roughly where it lies; the brighter the tile, the more items in '
            "this week's record. The count follows the sources read, not how much happened.</p>\n</div>\n</section>")

    rows = ""
    for s in items:
        tops = ", ".join(esc(t) for t in s["topics"])
        rows += ('<li><span class="when">' + s["when"] + '</span><span><a href="' + rhref + "#" + s["slug"] + '">' +
                 s["what"] + "</a>" + ('<span class="from">' + tops + "</span>" if tops else "") + "</span></li>")
    week = ('<section class="band week">\n<div class="week-main">\n<h2 class="band-h"><a href="' + rhref + '">' +
            esc(record["meta"]["title"]) + '</a></h2>\n<ol class="glance index">' + rows + "</ol>\n" +
            '<p class="more"><a href="' + rhref + '">The whole record, with sources</a></p>\n</div>\n')
    if still:
        week += ('<aside class="waiting" aria-labelledby="waiting-h"><h2 id="waiting-h">Waiting on</h2>\n' +
                 md(still[0]["text"]) + "</aside>\n")
    week += "</section>"

    figs = ""
    if edition["figures"]:
        cells = "".join('<li><a href="' + rhref + "#" + f["item"] + '"><span class="num">' + esc(f["value"]) +
                        '</span><span class="what">' + esc(f["label"]) + "</span></a></li>" for f in edition["figures"])
        figs = ('<section class="band numbers" aria-labelledby="numbers-h">\n<h2 class="band-h" id="numbers-h">The week '
                'in numbers</h2>\n<ol class="figs">' + cells + "</ol>\n</section>")

    chart_band = ('<section class="band cotw" aria-labelledby="cotw-h">\n<h2 class="band-h" id="cotw-h">Chart of the '
                  'week</h2>\n' + chart_figure(chart, up, "h3") + "\n</section>")

    cols = ""
    for scale, line in SCALES.items():
        latest = next((r for r in reports if r["meta"]["scale"] == scale), None)
        cols += '<li class="scale-col">' + scale_glyph(scale) + "<h3>" + esc(scale) + "</h3>"
        if latest:
            cols += ('<p class="rep"><a href="reports/' + latest["slug"] + '.html">' + esc(latest["meta"]["title"]) +
                     '</a></p><p class="sum">' + esc(latest["meta"]["summary"]) + "</p>")
        else:
            cols += '<p class="sum">' + esc(line) + "</p>"
        cols += "</li>"
    scales = ('<section class="band scales" aria-labelledby="scales-h">\n<h2 class="band-h" id="scales-h"><a href="'
              'reports/index.html">Reports at three scales</a></h2>\n<p class="band-intro">The same questions, asked of '
              "the country, the state and the ten counties.</p>\n<ol class=\"scale-cols\">" + cols + "</ol>\n</section>")

    picks = "".join('<li><p class="res-type">' + esc(r["meta"]["type"] if r["meta"]["type"] != "From the network" else
                                                       "From " + r["meta"]["org"]) +
                    '</p><a href="' + esc(r["meta"]["link"]) + '">' + esc(r["meta"]["title"]) + "</a></li>"
                    for r in resources[:4])
    dev = ('<section class="band dev" aria-labelledby="dev-h">\n<h2 class="band-h" id="dev-h"><a href="development/'
           'index.html">Just development</a></h2>\n<p class="band-intro">Ordinances, guides and partners\' work for '
           "development that leaves the people who live here better off.</p>\n<ul class=\"dev-list\">" + picks +
           '</ul>\n<p class="more"><a href="development/index.html">Every model and resource</a></p>\n</section>')

    by_topic = {}
    for r in records:
        for s in r["sections"]:
            if s["kind"] == "item":
                for t in s["topics"]:
                    by_topic[t] = by_topic.get(t, 0) + 1
    for r in reports:
        for t in r["topics"]:
            by_topic[t] = by_topic.get(t, 0) + 1
    chips = "".join('<li><a href="' + topic_href(t, up) + '">' + esc(t) + " <span>" + str(by_topic[t]) + "</span></a></li>"
                    for t in TOPICS if by_topic.get(t))
    explore = ('<section class="band explore-band" aria-labelledby="explore-h">\n<h2 class="band-h" id="explore-h">'
               '<a href="explore.html">Follow a subject</a></h2>\n<ul class="chips">' + chips + "</ul>\n</section>")

    coda = ('<p class="next-ed">The next edition is due ' + day_date(nxt) + ". " + (md(edition["text"])[3:-4] if
            edition["text"] else "") + "</p>")
    return "\n".join([hero, week, figs, chart_band, scales, dev, explore, coda])


def build():
    records = load_records()
    if not records:
        sys.exit("No records in content/records.")
    notes = load_notes()
    reports = load_reports()
    resources = load_resources()
    charts = load_charts()
    editions = load_editions()
    if not editions:
        sys.exit("No editions in content/editions.")
    problems = check_content(records, reports, resources, charts, editions)
    if problems:
        sys.exit("Build stopped:\n  " + "\n  ".join(problems))
    has_notes = bool(notes)
    by_slug = {r["slug"]: r for r in records}
    pages = {}

    def put(rel, title, body, current="", description="", wide=False):
        pages[rel] = page(rel, title, body, current, description, has_notes, wide)

    ed = editions[0]
    put("index.html", SITE_NAME, landing(ed, by_slug[ed["meta"]["record"]], charts[ed["meta"]["chart"]], reports,
                                         resources, records), "", ed["meta"]["summary"], wide=True)

    # editions
    erows = ""
    for e in editions:
        r = by_slug[e["meta"]["record"]]
        c = charts[e["meta"]["chart"]]
        erows += ('<li><span class="when">No. ' + esc(e["meta"]["number"]) + '</span><span><strong>' +
                  day_date(as_date(e["meta"]["date"])) + '</strong><span class="from">' + esc(e["meta"]["summary"]) +
                  ' Record: <a href="../records/' + r["slug"] + '.html">' + r["meta"]["title"] + '</a>. Chart: <a href="'
                  '../charts/' + c["slug"] + '.html">' + esc(c["title"]) + "</a>.</span></span></li>")
    put("editions/index.html", "Past editions", '<h1>Past editions</h1>\n<p class="intro">NEPA Next publishes every '
        "Friday. Each edition is the week's record, a chart of the week and whatever reports and resources came out "
        'with it.</p>\n<ol class="glance index">' + erows + "</ol>", "", "Every Friday edition of NEPA Next.")

    # records
    rows = "".join('<li><a href="' + r["slug"] + '.html">' + r["meta"]["title"] + "</a><p>" + r["meta"]["summary"] +
                   "</p></li>" for r in records)
    put("records/index.html", "Records", '<h1>Records</h1>\n<p class="intro">The weekly record of public decisions: '
        "what was decided or proposed, by whom and when, with a link to every source. Newest first.</p>\n"
        '<ol class="archive">' + rows + "</ol>", "records", "Every weekly record of NEPA Next, newest first.")
    for r in records:
        put("records/" + r["slug"] + ".html", r["meta"]["title"], record_html(r, "../"), "records", r["meta"]["summary"])

    # reports
    groups = ""
    for scale, line in SCALES.items():
        mine = [r for r in reports if r["meta"]["scale"] == scale]
        groups += ('<section class="scale-group"><h2>' + scale_glyph(scale) + "<span>" + esc(scale) + '</span></h2><p class='
                   '"intro">' + esc(line) + "</p>")
        if mine:
            groups += '<ol class="archive">' + "".join(
                '<li><a href="' + r["slug"] + '.html">' + esc(r["meta"]["title"]) + "</a><p>" + esc(r["meta"]["kind"]) +
                ", " + long_date(r["meta"]["date"]) + ". " + esc(r["meta"]["summary"]) + "</p></li>" for r in mine) + "</ol>"
        else:
            groups += '<p class="empty">Nothing at this scale yet.</p>'
        groups += "</section>"
    put("reports/index.html", "Reports", '<h1>Reports</h1>\n<p class="intro">Readings of the evidence behind the '
        "region's decisions, at three scales. " + KINDS["Reading"] + " " + KINDS["Piece"] + "</p>\n" + groups, "reports",
        "Reports on the United States, Pennsylvania and Northeastern Pennsylvania.")
    for r in reports:
        put("reports/" + r["slug"] + ".html", r["meta"]["title"], report_html(r, charts, "../"), "reports",
            r["meta"]["summary"])

    # charts
    used_in = {}
    for e in editions:
        used_in.setdefault(e["meta"]["chart"], []).append("Chart of the week, edition " + e["meta"]["number"])
    for r in reports:
        if r["meta"].get("chart"):
            used_in.setdefault(r["meta"]["chart"], []).append('In <a href="../reports/' + r["slug"] + '.html">' +
                                                              esc(r["meta"]["title"]) + "</a>")
    clist = sorted(charts.values(), key=lambda c: c["date"], reverse=True)
    crow = "".join('<li><a href="' + c["slug"] + '.html">' + esc(c["title"]) + "</a><p>" + esc(c["takeaway"]) + "</p></li>"
                   for c in clist)
    put("charts/index.html", "Charts", '<h1>Charts</h1>\n<p class="intro">One chart each Friday, drawn from a public '
        "source and checked against it. Every chart has its numbers in a table beneath it.</p>\n<ol class=\"archive\">" +
        crow + "</ol>", "charts", "Every chart NEPA Next has published.")
    for c in clist:
        put("charts/" + c["slug"] + ".html", c["title"], '<article class="prose chartpage"><p class="kicker">Chart, ' +
            long_date(c["date"]) + "</p>" + chart_figure(c, "../", "h1", link=False) + "<p class=\"filed\">" +
            ". ".join(used_in.get(c["slug"], [])) + ".</p></article>", "charts", c["takeaway"])

    # just development
    sections = ""
    for t, line in RESOURCE_TYPES.items():
        mine = [r for r in resources if r["meta"]["type"] == t]
        sections += '<section class="res-group"><h2>' + esc(t) + '</h2><p class="intro">' + esc(line) + "</p>"
        if mine:
            sections += '<ul class="res-list">' + "".join(resource_item(r, "../") for r in mine) + "</ul>"
        elif t == "Opportunity":
            sections += ('<p class="empty">No open deadlines this week. When a grant, a comment period or a call has a '
                         "date, it goes here, with the date first.</p>")
        else:
            sections += '<p class="empty">Nothing here yet.</p>'
        sections += "</section>"
    put("development/index.html", "Just development", '<h1>Just development</h1>\n<p class="intro">Development that '
        "leaves the people who live here better off is a choice places make, one ordinance and one agreement at a time. "
        "This page gathers what others in the region and the wider Appalachian network have written, passed or learned, "
        "so it can be read side by side. Each entry links to its own source and credits whoever made it.</p>\n" +
        sections, "development", "Models, guides and resources for development in Northeastern Pennsylvania.")

    # topics and places
    by_topic = {t: [] for t in TOPICS}
    by_place = {p: [] for p in PLACES}
    for r in records:
        for s in r["sections"]:
            if s["kind"] != "item":
                continue
            entry = (s["when"], s["what"], "records/" + r["slug"] + ".html#" + s["slug"], r["meta"]["title"])
            for t in s["topics"]:
                by_topic[t].append(entry)
            for p in s["places"]:
                by_place[p].append(entry)
    for r in reports:
        d = as_date(r["meta"]["date"])
        entry = (str(d.day) + " " + MONTHS[d.month - 1][:3], esc(r["meta"]["title"]), "reports/" + r["slug"] + ".html",
                 "Report, " + esc(r["meta"]["scale"]))
        for t in r["topics"]:
            by_topic[t].append(entry)
        for p in r["places"]:
            by_place[p].append(entry)

    used_topics = [t for t in TOPICS if by_topic[t]]
    tlist = "".join('<li><a href="' + slugify(t) + '.html">' + t + '</a><p>' + TOPICS[t] + " " +
                    str(len(by_topic[t])) + (" entry." if len(by_topic[t]) == 1 else " entries.") + "</p></li>"
                    for t in used_topics)
    put("topics/index.html", "Topics", '<h1>Topics</h1>\n<p class="intro">Each item in a record, and each report, is '
        "filed under one or more topics. A topic's page lists them from every week, newest first.</p>\n"
        '<ol class="archive">' + tlist + "</ol>", "explore", "The subjects NEPA Next follows, week by week.")
    for t in used_topics:
        put("topics/" + slugify(t) + ".html", t, '<p class="kicker">Topic</p><h1>' + t + '</h1>\n<p class="intro">' +
            TOPICS[t] + "</p>\n" + index_list(by_topic[t], "../"), "explore", TOPICS[t])

    plist = ""
    for p in PLACES:
        n = len(by_place[p])
        label = p if p in COUNTIES else p + ", statewide"
        if n:
            plist += ('<li><a href="' + slugify(p) + '.html">' + label + "</a><p>" + str(n) +
                      (" entry." if n == 1 else " entries.") + "</p></li>")
        else:
            plist += "<li><span class=\"none\">" + label + "</span><p>Nothing recorded yet.</p></li>"
    put("places/index.html", "Counties", '<h1>Counties</h1>\n<p class="intro">The ten counties NEPA Next covers, and '
        "the state decisions that reach them. A county's page lists every item and report that names it.</p>\n"
        '<ol class="archive compact">' + plist + "</ol>", "explore", "The ten counties of Northeastern Pennsylvania.")
    for p in PLACES:
        if by_place[p]:
            intro = ("Items and reports that name " + p + "." if p in COUNTIES else
                     "State decisions and statewide developments that bear on the region.")
            put("places/" + slugify(p) + ".html", p, '<p class="kicker">' + ("County" if p in COUNTIES else "Statewide") +
                "</p><h1>" + p + '</h1>\n<p class="intro">' + intro + "</p>\n" + index_list(by_place[p], "../"),
                "explore", intro)

    counts, statewide = counts_for(records)
    explore = ('<h1>Explore</h1>\n<p class="intro">Follow one subject or one county across every week.</p>\n'
               '<div class="explore-grid"><section><h2><a href="places/index.html">Counties</a></h2>' +
               tile_map(counts, statewide, "", "Items in every record so far, by county", "all") +
               '<p class="map-note">Every record so far. Darker tiles have more items; select a tile to see them.</p>'
               '</section><section><h2><a href="topics/index.html">Topics</a></h2><ul class="chips">' +
               "".join('<li><a href="' + topic_href(t, "") + '">' + esc(t) + " <span>" + str(len(by_topic[t])) +
                       "</span></a></li>" for t in used_topics) + "</ul></section></div>")
    put("explore.html", "Explore", explore, "explore", "Follow a subject or a county across every week.")

    corr = []
    for r in records:
        for s in r["sections"]:
            if s["kind"] == "section" and s["title"].lower() == "corrections":
                corr.append('<h2 class="section"><a href="records/' + r["slug"] + '.html#corrections">' +
                            r["meta"]["title"] + "</a></h2>\n" + md(s["text"]))
    corr_body = ('<article class="prose"><h1>Corrections</h1>\n<p>When a record gets something wrong, the record is '
                 "corrected in place and a dated note at its foot says what changed and why. Every such note is "
                 "listed here, newest record first.</p>\n" +
                 ("\n".join(corr) if corr else "<p>No corrections so far.</p>") + "</article>")
    put("corrections.html", "Corrections", corr_body, "", "Every correction NEPA Next has made.")

    if notes:
        nrows = "".join('<li><a href="' + n["slug"] + '.html">' + n["meta"]["title"] + "</a><p>" + n["meta"]["summary"] +
                        "</p></li>" for n in notes)
        put("notes/index.html", "Notes", '<h1>Notes</h1>\n<p class="intro">Field notes are the editor\'s own, '
            "written in his voice: what he saw or did, and what he makes of it. Records keep to what the sources "
            'report.</p>\n<ol class="archive">' + nrows + "</ol>", "notes", "Field notes by the editor.")
        for n in notes:
            put("notes/" + n["slug"] + ".html", n["meta"]["title"], '<article class="prose note"><h1>' +
                n["meta"]["title"] + '</h1>\n<p class="byline">A note by the editor, ' + long_date(n["meta"]["date"]) +
                ".</p>\n" + md(n["body"]) + "</article>", "notes", n["meta"]["summary"])

    am, ab = read(os.path.join(CONTENT, "about.md"))
    put("about.html", am["title"], '<article class="prose"><h1>' + am["title"] + "</h1>\n" + md(ab) + "</article>",
        "about", "What NEPA Next is, how it is made, and who edits it.")
    put("404.html", "Not found", '<article class="prose"><h1>Not found</h1><p>That page is not here. The '
        '<a href="/index.html">front page</a> and the <a href="/records/index.html">list of records</a> are.</p>'
        "</article>")

    # the feed: records and reports together, newest first
    feed_items = []
    for r in records:
        feed_items.append((r["meta"]["date"], r["meta"]["title"], "records/" + r["slug"] + ".html", r["meta"]["summary"],
                           record_html(r, BASE_URL)))
    for r in reports:
        feed_items.append((r["meta"]["date"], r["meta"]["title"], "reports/" + r["slug"] + ".html", r["meta"]["summary"],
                           report_html(r, charts, BASE_URL)))
    feed_items.sort(key=lambda x: x[0], reverse=True)
    entries = ""
    for date, title, rel, summary, body in feed_items:
        url = BASE_URL + rel
        entries += ("<entry><title>" + esc(title) + "</title><link href=\"" + url + "\"/><id>" + url + "</id><updated>" +
                    date + "T12:00:00Z</updated><summary>" + esc(summary) + "</summary><content type=\"html\">" +
                    esc(body) + "</content></entry>\n")
    pages["feed.xml"] = ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n<title>' +
                         SITE_NAME + "</title>\n<subtitle>" + TAGLINE + "</subtitle>\n<link href=\"" + BASE_URL +
                         "\"/>\n<link rel=\"self\" href=\"" + BASE_URL + "feed.xml\"/>\n<id>" + BASE_URL + "</id>\n<updated>" +
                         feed_items[0][0] + "T12:00:00Z</updated>\n<author><name>" + SITE_NAME + "</name></author>\n" +
                         entries + "</feed>\n")
    pages["favicon.svg"] = FAVICON

    problems = check_public(pages)
    if problems:
        sys.exit("Build stopped, nothing written:\n  " + "\n  ".join(problems))

    for rel, text in pages.items():
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8", newline="\n").write(text)

    html_pages = [rel for rel in pages if rel.endswith(".html") and rel != "404.html"]
    urls = sorted(BASE_URL + ("" if rel == "index.html" else rel) for rel in html_pages)
    sitemap = ('<?xml version="1.0" encoding="utf-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
               "".join("<url><loc>" + u + "</loc></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8", newline="\n").write(sitemap)
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8", newline="\n").write(
        "User-agent: *\nAllow: /\nSitemap: " + BASE_URL + "sitemap.xml\n")

    print("built", len(editions), "edition(s),", len(records), "record(s),", len(reports), "report(s),", len(charts),
          "chart(s),", len(resources), "resource(s),", len(notes), "note(s),", len(html_pages) + 1, "pages; checks clean")


if __name__ == "__main__":
    build()
