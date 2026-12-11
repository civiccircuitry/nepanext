"""Builds the NEPA Next site from content/ into the repository root.

Run from the repository folder:  python build.py
Every page is plain HTML with relative links. Records live in content/records/, one Markdown
file a week, named by the last day of the week it covers. Notes, when there are any, live in
content/notes/. The build checks every page before it writes anything (see check_public), and
stops with a message if a check fails, so nothing broken reaches the main branch.

A record item may end with two plain lines, which the build takes out of the text and shows as
links under the item:
    Topics: Data centers; Energy and power costs
    Where: Luzerne County; Pennsylvania
Topics must come from TOPICS and places from PLACES below. The build writes a page for each
topic and each place that has items, so a reader can follow one subject across the weeks.
"""
import hashlib
import html
import os
import re
import sys

import markdown

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE_NAME = "NEPA Next"
TAGLINE = "A weekly record of public decisions in Northeastern Pennsylvania"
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
}
COUNTIES = ["Carbon County", "Columbia County", "Lackawanna County", "Luzerne County", "Monroe County",
            "Pike County", "Schuylkill County", "Susquehanna County", "Wayne County", "Wyoming County"]
PLACES = COUNTIES + ["Pennsylvania"]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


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


def md(text):
    return markdown.markdown(text, extensions=["extra", "sane_lists"])


def slugify(text, limit=60):
    text = re.sub(r"<[^>]+>", "", text).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:limit]


def long_date(iso):
    y, m, d = iso.split("-")
    return str(int(d)) + " " + MONTHS[int(m) - 1] + " " + y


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
                    names = [n.strip().rstrip(".") for n in m.group(2).split(";") if n.strip()]
                    (topics if m.group(1) == "Topics" else places).extend(names)
                else:
                    kept.append(line)
            sections.append({"kind": "item", "when": when.strip(), "what": what.strip(), "slug": slugify(what),
                             "text": "\n".join(kept), "topics": topics, "places": places})
        else:
            sections.append({"kind": "section", "title": heading, "text": text})
    return lead, sections


def load_records():
    folder = os.path.join(CONTENT, "records")
    out = []
    for name in sorted(os.listdir(folder), reverse=True):
        if not name.endswith(".md"):
            continue
        meta, body = read(os.path.join(folder, name))
        for key in ("title", "window", "date", "summary"):
            if key not in meta:
                sys.exit("Record " + name + " has no '" + key + "' line in its front matter.")
        lead, sections = split_sections(body)
        out.append({"slug": name[:-3], "meta": meta, "lead": lead, "sections": sections})
    return out


def load_notes():
    folder = os.path.join(CONTENT, "notes")
    out = []
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder), reverse=True):
        if name.endswith(".md"):
            meta, body = read(os.path.join(folder, name))
            for key in ("title", "date", "summary"):
                if key not in meta:
                    sys.exit("Note " + name + " has no '" + key + "' line in its front matter.")
            out.append({"slug": name[:-3], "meta": meta, "body": body})
    return out


# ---------------------------------------------------------------- checks

def check_tags(records):
    problems = []
    for r in records:
        for s in r["sections"]:
            if s["kind"] != "item":
                continue
            for t in s["topics"]:
                if t not in TOPICS:
                    problems.append(r["slug"] + ", '" + s["what"] + "': topic '" + t + "' is not one of: " +
                                    "; ".join(TOPICS))
            for p in s["places"]:
                if p not in PLACES:
                    problems.append(r["slug"] + ", '" + s["what"] + "': place '" + p + "' is not one of: " +
                                    "; ".join(PLACES))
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
    """Every built page, before anything is written: no private terms, no long dashes."""
    problems = []
    for rel, text in pages.items():
        visible = re.sub(r"<[^>]+>", " ", text)
        if fingerprints(visible) & PRIVATE:
            problems.append(rel + ": a private working term appears in the page text.")
        for pat in PRIVATE_PATTERNS:
            if re.search(pat, visible):
                problems.append(rel + ": an internal identifier appears (" + pat + ").")
        for ch, name in ((chr(0x2014), "an em dash"), (chr(0x2013), "an en dash")):
            if ch in visible:
                problems.append(rel + ": " + name + " appears; the site's style uses none.")
    return problems


# ---------------------------------------------------------------- pages

NAV = [("index.html", "This week", "home"), ("records/index.html", "Records", "records"),
       ("topics/index.html", "Topics", "topics"), ("places/index.html", "Counties", "places"),
       ("about.html", "About", "about")]


def page(rel, title, body, current="", description="", notes=False):
    depth = rel.count("/")
    up = "../" * depth
    nav = list(NAV)
    if notes:
        nav.insert(4, ("notes/index.html", "Notes", "notes"))
    links = "".join('<a href="' + up + h + '"' + (' aria-current="page"' if k == current else "") + ">" + n + "</a>"
                    for h, n, k in nav)
    links += '<a href="https://nepadata.com">NEPA Data</a>'
    full = title if title == SITE_NAME else title + " | " + SITE_NAME
    desc = html.escape(description or TAGLINE)
    canonical = BASE_URL + ("" if rel == "index.html" else rel)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>""" + html.escape(full) + """</title>
<meta name="description" content=\"""" + desc + """\">
<link rel="canonical" href=\"""" + canonical + """\">
<meta property="og:site_name" content=\"""" + SITE_NAME + """\">
<meta property="og:type" content=\"""" + ("article" if rel.startswith("records/2") else "website") + """\">
<meta property="og:title" content=\"""" + html.escape(title) + """\">
<meta property="og:description" content=\"""" + desc + """\">
<meta property="og:url" content=\"""" + canonical + """\">
<meta name="twitter:card" content="summary">
<link rel="stylesheet" href=\"""" + up + """style.css">
<link rel="alternate" type="application/atom+xml" title="NEPA Next records" href=\"""" + up + """feed.xml">
</head>
<body>
<a class="skip" href="#main">Skip to the content</a>
<header class="mast">
  <a class="mark" href=\"""" + up + """index.html">NEPA <span>Next</span></a>
  <p class="tag">""" + TAGLINE + """</p>
  <nav aria-label="Site">""" + links + """</nav>
</header>
<main id="main">
""" + body + """
</main>
<footer class="foot">
  <p>NEPA Next. Every item links to its sources. Follow by <a href=\"""" + up + """feed.xml">feed</a>.
  Mistakes are corrected in place and listed on the <a href=\"""" + up + """corrections.html">corrections</a> page.</p>
</footer>
</body>
</html>
"""


def topic_href(t, up):
    return up + "topics/" + slugify(t) + ".html"


def place_href(p, up):
    return up + "places/" + slugify(p) + ".html"


def filed_line(s, up):
    bits = []
    if s["topics"]:
        bits.append("Filed under " + ", ".join('<a href="' + topic_href(t, up) + '">' + html.escape(t) + "</a>"
                                             for t in s["topics"]) + ".")
    if s["places"]:
        bits.append("Where: " + ", ".join('<a href="' + place_href(p, up) + '">' + html.escape(p) + "</a>"
                                         for p in s["places"]) + ".")
    return '<p class="filed">' + " ".join(bits) + "</p>" if bits else ""


def record_html(r, up):
    items = [s for s in r["sections"] if s["kind"] == "item"]
    toc = "".join('<li><span class="when">' + s["when"] + '</span> <a href="#' + s["slug"] + '">' + s["what"] +
                  "</a></li>" for s in items)
    out = ['<article class="record">', "<h1>" + r["meta"]["title"] + "</h1>"]
    if r["lead"].strip():
        out.append(md(r["lead"]))
    out.append('<ol class="glance">' + toc + "</ol>")
    for s in r["sections"]:
        if s["kind"] == "item":
            out.append('<h2 class="item" id="' + s["slug"] + '"><span class="when">' + s["when"] +
                       '</span><span class="what">' + s["what"] + "</span></h2>")
            out.append(md(s["text"]))
            out.append(filed_line(s, up))
        else:
            sid = slugify(s["title"])
            out.append('<h2 class="section" id="' + sid + '">' + s["title"] + "</h2>")
            out.append(md(s["text"]))
    out.append('<p class="stamp">Covers ' + r["meta"]["window"] + ". Published " + long_date(r["meta"]["date"]) +
               ".</p>")
    out.append("</article>")
    return "\n".join(x for x in out if x)


def index_list(entries, up):
    """entries: (when, headline, record slug, item slug, record title)"""
    rows = []
    for when, what, rslug, islug, rtitle in entries:
        rows.append('<li><span class="when">' + when + '</span><span><a href="' + up + "records/" + rslug + ".html#" +
                    islug + '">' + what + '</a><span class="from">' + rtitle + "</span></span></li>")
    return '<ol class="glance index">' + "".join(rows) + "</ol>"


def build():
    records = load_records()
    if not records:
        sys.exit("No records in content/records.")
    notes = load_notes()
    problems = check_tags(records)
    if problems:
        sys.exit("Build stopped:\n  " + "\n  ".join(problems))
    has_notes = bool(notes)
    pages = {}

    def put(rel, title, body, current="", description=""):
        pages[rel] = page(rel, title, body, current, description, has_notes)

    latest = records[0]
    put("index.html", SITE_NAME, record_html(latest, ""), "home", latest["meta"]["summary"])

    rows = "".join('<li><a href="' + r["slug"] + '.html">' + r["meta"]["title"] + "</a><p>" + r["meta"]["summary"] +
                   "</p></li>" for r in records)
    put("records/index.html", "Records", "<h1>Records</h1>\n<ol class=\"archive\">" + rows + "</ol>", "records",
        "Every weekly record of NEPA Next, newest first.")
    for r in records:
        put("records/" + r["slug"] + ".html", r["meta"]["title"], record_html(r, "../"), "records", r["meta"]["summary"])

    by_topic = {t: [] for t in TOPICS}
    by_place = {p: [] for p in PLACES}
    for r in records:
        for s in r["sections"]:
            if s["kind"] != "item":
                continue
            entry = (s["when"], s["what"], r["slug"], s["slug"], r["meta"]["title"])
            for t in s["topics"]:
                by_topic[t].append(entry)
            for p in s["places"]:
                by_place[p].append(entry)

    used_topics = [t for t in TOPICS if by_topic[t]]
    tlist = "".join('<li><a href="' + slugify(t) + '.html">' + t + '</a><p>' + TOPICS[t] + " " +
                    str(len(by_topic[t])) + (" item." if len(by_topic[t]) == 1 else " items.") + "</p></li>"
                    for t in used_topics)
    put("topics/index.html", "Topics", '<h1>Topics</h1>\n<p class="intro">Each item in a record is filed under one '
        "or more topics. A topic's page lists its items from every week, newest first.</p>\n"
        '<ol class="archive">' + tlist + "</ol>", "topics", "The subjects NEPA Next follows, week by week.")
    for t in used_topics:
        put("topics/" + slugify(t) + ".html", t, "<h1>" + t + '</h1>\n<p class="intro">' + TOPICS[t] + "</p>\n" +
            index_list(by_topic[t], "../"), "topics", TOPICS[t])

    plist = ""
    for p in PLACES:
        n = len(by_place[p])
        label = p if p in COUNTIES else p + ", statewide"
        if n:
            plist += ('<li><a href="' + slugify(p) + '.html">' + label + "</a><p>" + str(n) +
                      (" item." if n == 1 else " items.") + "</p></li>")
        else:
            plist += "<li><span class=\"none\">" + label + "</span><p>Nothing recorded yet.</p></li>"
    put("places/index.html", "Counties", '<h1>Counties</h1>\n<p class="intro">The ten counties NEPA Next covers, and '
        "the state decisions that reach them. A county's page lists every item that names it.</p>\n"
        '<ol class="archive compact">' + plist + "</ol>", "places", "The ten counties of Northeastern Pennsylvania.")
    for p in PLACES:
        if by_place[p]:
            intro = ("Items that name " + p + "." if p in COUNTIES else
                     "State decisions and statewide developments that bear on the region.")
            put("places/" + slugify(p) + ".html", p, "<h1>" + p + '</h1>\n<p class="intro">' + intro + "</p>\n" +
                index_list(by_place[p], "../"), "places", intro)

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
        '<a href="/index.html">latest record</a> and the <a href="/records/index.html">list of records</a> are.</p>'
        "</article>")

    problems = check_public(pages)
    if problems:
        sys.exit("Build stopped, nothing written:\n  " + "\n  ".join(problems))

    for rel, text in pages.items():
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8", newline="\n").write(text)

    updated = records[0]["meta"]["date"] + "T12:00:00Z"
    entries = ""
    for r in records:
        url = BASE_URL + "records/" + r["slug"] + ".html"
        entries += ("<entry><title>" + html.escape(r["meta"]["title"]) + "</title><link href=\"" + url + "\"/><id>" +
                    url + "</id><updated>" + r["meta"]["date"] + "T12:00:00Z</updated><summary>" +
                    html.escape(r["meta"]["summary"]) + "</summary><content type=\"html\">" +
                    html.escape(record_html(r, BASE_URL)) + "</content></entry>\n")
    feed = ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n<title>' + SITE_NAME +
            "</title>\n<subtitle>" + TAGLINE + "</subtitle>\n<link href=\"" + BASE_URL + "\"/>\n<link rel=\"self\" href=\"" +
            BASE_URL + "feed.xml\"/>\n<id>" + BASE_URL + "</id>\n<updated>" + updated + "</updated>\n<author><name>" +
            SITE_NAME + "</name></author>\n" + entries + "</feed>\n")
    open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8", newline="\n").write(feed)

    urls = sorted(BASE_URL + ("" if rel == "index.html" else rel) for rel in pages if rel != "404.html")
    sitemap = ('<?xml version="1.0" encoding="utf-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
               "".join("<url><loc>" + u + "</loc></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8", newline="\n").write(sitemap)
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8", newline="\n").write(
        "User-agent: *\nAllow: /\nSitemap: " + BASE_URL + "sitemap.xml\n")

    print("built", len(records), "record(s),", len(notes), "note(s),", len(pages), "pages; checks clean")


if __name__ == "__main__":
    build()
