# NEPA Next

Public decisions in Northeastern Pennsylvania, published every Friday at nepanext.com.

The site is static. `build.py` turns what is in `content/` into the pages at the repository root,
and GitHub Pages publishes the main branch. A merged pull request is how an edition is published.

## Building

    python build.py

It needs Python 3 and the `markdown` package. The build checks every page before it writes
anything, and stops with a message naming the file and the problem if a check fails.

## What a Friday needs

1. The week's record in `content/records/`.
2. A chart in `content/charts/`.
3. An edition file in `content/editions/`, named by the Friday's date, that points at both.
4. The week's Rundown in `content/rundown/`.
5. Any reports or resources that are ready. Neither is required every week.

The front page is built from the newest edition.

## An edition

    number: 2
    date: 2026-12-18
    record: 2026-12-15
    chart: 2026-12-18-some-chart
    summary: One sentence for the front page and the editions list.
    ---
    One or two plain sentences, shown at the foot of the front page.

    Figure: 25,000 dollars | a day, the penalty for a violation | the-item-anchor

`date` must be a Friday. Each `Figure:` line is a number from the record, a short label, and the
anchor of the record item it comes from (the item's address after `#`); the build stops if the
anchor is not an item of that record. Up to four figures read best.

## A record

One file a week in `content/records/`, named by the last day of the week it covers
(`2026-12-08.md`). It starts with four lines and a separator:

    title: The week of 30 November to 8 December 2026
    window: 30 November to 8 December 2026
    date: 2026-12-09
    summary: One sentence naming the week's items.
    ---

Then one section per item, newest first, its heading the date and the headline:

    ## 4 Dec | The state signs its first data center agreements

    What the sources report.

    Sources: [Outlet, date](address); [Outlet, date](address).

    Topics: Data centers; Energy and power costs
    Where: Luzerne County; Schuylkill County

`Topics` and `Where` are optional, and each name must be one of those listed in `build.py`
(`TOPICS` and `PLACES`); the build says which if one is not. They are shown under the item and
build the topic and county pages and the county map.

After the items, a `## Still open` section lists what is waiting on an outcome; the front page
shows it as "Waiting on". A record that has been corrected ends with a `## Corrections` section,
one dated note per correction; the build lists every such note on the corrections page.

## A report

One Markdown file in `content/reports/`:

    title: The headline
    date: 2026-12-11
    kind: Reading
    scale: Pennsylvania
    summary: One sentence.
    chart: 2026-12-11-some-chart
    topics: Population
    where: Pennsylvania
    ---
    The report, in Markdown, ending with its sources.

`kind` is Reading or Piece. `scale` is United States, Pennsylvania, or Northeastern Pennsylvania.
`chart`, `topics` and `where` are optional. The front page shows the newest report at each scale.

## A chart

One JSON file in `content/charts/`. Every chart has `title`, `date`, `kind`, `takeaway`,
`source`, `source_url`, and `columns` and `rows` for the table shown beneath it. Two kinds are
drawn:

1. `signed-bars`: a `data` list of `label` and `value` (and an optional `note`), with `decimals`,
   `suffix` and `axis`. Bars run from a zero line, one color each way.
2. `timeline`: `points` of `year`, `value`, `label` (and an optional `short` label for phones), an
   optional `range` of `year`, `low`, `high` and `label`, with `ymax`, `grid`, `unit` and `axis`.

The two files of 11 December 2026 are working examples. Each chart is drawn twice, once for wide
screens and once for phones, and has a hover label on every bar.

## The Rundown

One JSON file a week in `content/rundown/`, named by the Friday's date, with `date`, `window` and
a list of `items`. Each item has:

    {"c": "dc", "s": "region", "d": "2026-12-10", "o": "Outlet", "t": "Headline as printed",
     "u": "https://the.source/page", "n": "One plain sentence on what the source reports."}

`c` is the subject: dc (data centers), energy, land (land, water and mine lands), dev
(development, housing and transit), gov (government and budgets), econ (jobs and the economy),
health (health, services and democracy) or data (research and data). `s` is the scale: region,
pa, appalachia or nation. The build draws the bars on the front page and the Rundown page from
these, and stops if a field is missing, a subject or scale is unknown, or a link is not https.

## A resource

One Markdown file in `content/network/` for the Policy and development page:

    title: The title as its source prints it
    type: Model
    org: Who made it
    link: https://its.own.page
    date: 2026-04-22
    topics: Data centers
    where: Monroe County
    ---
    Two or three plain sentences on what it is.

`type` is Opportunity, Policy, Model, Guide, or From the network. `date`, `topics` and `where` are
optional. An Opportunity should have a date. Work from partner organizations is linked to their
own public pages and credited to them.

## A note

Field notes by the editor go in `content/notes/`, with `title`, `date` and `summary` lines and the
separator. The Notes page appears in the menu once there is one.
