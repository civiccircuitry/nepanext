"""Builds the NEPA Next site from content/ into the repository root.

Run from the repository folder:  python build.py
Every page is plain HTML with relative links, so the site works at its GitHub Pages address
and, unchanged, at a custom domain later. Records live in content/records/, one Markdown file
a week, named by the last day of the week it covers.
"""
import datetime, html, os, re, sys
import markdown

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE_NAME = "NEPA Next"
TAGLINE = "A weekly record of public decisions in Northeastern Pennsylvania"
# The address the feed uses for links. Change it when the custom domain is pointed here.
BASE_URL = "https://civiccircuitry.github.io/nepanext/"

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

def rail(body_html):
    """Turns an h2 written as 'date | title' into a heading with a date in the margin."""
    def sub(m):
        inner = m.group(1)
        if " | " in inner:
            d, t = inner.split(" | ", 1)
            slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", t).lower()).strip("-")[:60]
            return ('<h2 class="item" id="' + slug + '"><span class="when">' + d +
                    '</span><span class="what">' + t + "</span></h2>")
        return '<h2 class="section">' + inner + "</h2>"
    return re.sub(r"<h2>(.*?)</h2>", sub, body_html)

def headings(body):
    out = []
    for line in body.splitlines():
        m = re.match(r"## (.+?) \| (.+)$", line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out

def page(title, body, depth=0, current="", description=""):
    up = "../" * depth
    nav = [("index.html", "This week", "home"), ("records/index.html", "Records", "records"),
           ("about.html", "About", "about")]
    links = "".join('<a href="' + up + h + '"' + (' aria-current="page"' if k == current else "") + ">" + n + "</a>"
                    for h, n, k in nav)
    links += '<a href="https://nepadata.com">NEPA Data</a>'
    full = title if title == SITE_NAME else title + " | " + SITE_NAME
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>""" + html.escape(full) + """</title>
<meta name="description" content=\"""" + html.escape(description or TAGLINE) + """\">
<link rel="stylesheet" href=\"""" + up + """style.css">
<link rel="alternate" type="application/atom+xml" title="NEPA Next records" href=\"""" + up + """feed.xml">
</head>
<body>
<a class="skip" href="#main">Skip to the record</a>
<header class="mast">
  <a class="mark" href=\"""" + up + """index.html">NEPA <span>Next</span></a>
  <p class="tag">""" + TAGLINE + """</p>
  <nav aria-label="Site">""" + links + """</nav>
</header>
<main id="main">
""" + body + """
</main>
<footer class="foot">
  <p>NEPA Next. Every item links to its sources. Follow by <a href=\"""" + up + """feed.xml">feed</a>.</p>
</footer>
</body>
</html>
"""

def records():
    folder = os.path.join(CONTENT, "records")
    out = []
    for name in sorted(os.listdir(folder), reverse=True):
        if name.endswith(".md"):
            meta, body = read(os.path.join(folder, name))
            out.append((name[:-3], meta, body))
    return out

def record_html(slug, meta, body, depth):
    items = headings(body)
    def anchor(t):
        return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60]
    toc = "".join('<li><span class="when">' + d + '</span> <a href="#' + anchor(t) + '">' + t + "</a></li>" for d, t in items)
    return ('<article class="record">\n<h1>' + meta["title"] +
            "</h1>\n<ol class=\"glance\">" + toc + "</ol>\n" + rail(md(body)) +
            '\n<p class="stamp">Published ' + meta["date"] + ".</p>\n</article>")

def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)

def main():
    recs = records()
    if not recs:
        sys.exit("No records in content/records.")
    slug, meta, body = recs[0]
    write("index.html", page(SITE_NAME, record_html(slug, meta, body, 0), 0, "home", meta["summary"]))
    rows = "".join('<li><a href="' + s + '.html">' + m["title"] + '</a><p>' + m["summary"] + "</p></li>"
                   for s, m, b in recs)
    write("records/index.html", page("Records", '<h1>Records</h1>\n<ol class="archive">' + rows + "</ol>", 1, "records"))
    for s, m, b in recs:
        write("records/" + s + ".html", page(m["title"], record_html(s, m, b, 1), 1, "records", m["summary"]))
    am, ab = read(os.path.join(CONTENT, "about.md"))
    write("about.html", page(am["title"], "<article class=\"prose\"><h1>" + am["title"] + "</h1>\n" + md(ab) + "</article>", 0, "about"))
    write("404.html", page("Not found", '<article class="prose"><h1>Not found</h1><p>That page is not here. '
                           'The <a href="index.html">latest record</a> and the <a href="records/index.html">list of records</a> are.</p></article>'))
    updated = recs[0][1]["date"] + "T12:00:00Z"
    entries = ""
    for s, m, b in recs:
        url = BASE_URL + "records/" + s + ".html"
        entries += ("<entry><title>" + html.escape(m["title"]) + "</title><link href=\"" + url + "\"/><id>" + url +
                    "</id><updated>" + m["date"] + "T12:00:00Z</updated><summary>" + html.escape(m["summary"]) +
                    "</summary><content type=\"html\">" + html.escape(record_html(s, m, b, 1)) + "</content></entry>\n")
    write("feed.xml", '<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n<title>' + SITE_NAME +
          "</title>\n<subtitle>" + TAGLINE + "</subtitle>\n<link href=\"" + BASE_URL + "\"/>\n<link rel=\"self\" href=\"" +
          BASE_URL + "feed.xml\"/>\n<id>" + BASE_URL + "</id>\n<updated>" + updated + "</updated>\n<author><name>" + SITE_NAME +
          "</name></author>\n" + entries + "</feed>\n")
    print("built", len(recs), "record(s)")

if __name__ == "__main__":
    main()
