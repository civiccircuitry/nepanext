# NEPA Next

A weekly record of public decisions in Northeastern Pennsylvania, published at nepanext.com.

The site is static. `build.py` turns the Markdown in `content/` into the pages at the repository
root, and GitHub Pages publishes the main branch. A merged pull request is how a record is
published.

## Building

    python build.py

It needs Python 3 and the `markdown` package. The build checks every page before it writes
anything, and stops with a message naming the file and the problem if a check fails.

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
build the topic and county pages.

After the items, a `## Still open` section lists what is waiting on an outcome. A record that has
been corrected ends with a `## Corrections` section, one dated note per correction; the build
lists every such note on the corrections page.

## A note

Field notes by the editor go in `content/notes/`, with `title`, `date` and `summary` lines and the
separator. The Notes page appears in the menu once there is one.
