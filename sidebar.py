#!/usr/bin/env python3
"""Generate the wiki's _Sidebar.md from the pages (see README.md, "Sidebar").

Usage: python3 sidebar.py <wiki folder> <wiki.json>
GitHub's own sidebar lists the pages alphabetically with every heading of each page. A wiki.json in the pages folder
replaces it by a generated _Sidebar.md: the pages in the order you give, each with its headings up to a depth of
your choice (keys starting with "//" are comments, trailing commas are tolerated):
  sidebar_order       ["core", "addons", ...]  page names (file names without .md) in the order wanted; Home is always
                      first, pages not listed follow alphabetically
  sidebar_max_level   3      headings up to this level go into a page's outline (1 = the pages only)
  sidebar_numbered    false  true: 1, 1.1, 1.1.1 in front of the entries (the pages themselves stay as they are)
  sidebar_collapsed   true   each page is a collapsible block; true: closed at first, false: open
  sidebar_badges      false  false | "only" | "both": the page's file badge (badges.json, type "file") in place of /
                      in front of the page title - the badge conversion turns the link into the badge
The title of a page is its first level-1 heading (the file name without it). _Sidebar.md is written into the wiki
only, never into the pages folder. A _Sidebar.md of the pages folder wins: then nothing is generated.
"""
import json, re, sys, pathlib

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")


def load(path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    cfg = json.loads(text)
    return {k: v for k, v in cfg.items() if not k.startswith("//")} if isinstance(cfg, dict) else {}


def plain(text):
    """The text of a heading without inline markup: HTML tags, emphasis, code spans, links (their text stays)."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`~]+", "", text)
    return text.strip()


def anchor(text, seen):
    """GitHub's heading anchor: lower case, punctuation dropped, spaces to hyphens; a repeated anchor gets -1, -2, ..."""
    a = re.sub(r"[^\w\- ]", "", plain(text).lower()).replace(" ", "-")
    n = seen.get(a, 0)
    seen[a] = n + 1
    return a if n == 0 else "%s-%d" % (a, n)


def outline(path, max_level):
    """(title, [(level, text, anchor)]) of a page: the title from the first level-1 heading, the entries from the
    headings of level 2 to max_level (fenced code blocks skipped). Every heading counts for the anchors."""
    title, entries, seen, fence = None, [], {}, False
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        m = HEADING.match(line)
        if not m:
            continue
        level, text = len(m.group(1)), m.group(2)
        a = anchor(text, seen)
        if level == 1:
            if title is None:
                title = plain(text)
            continue
        if level <= max_level:
            entries.append((level, plain(text), a))
    return title or path.stem, entries


def numbering(entries):
    """The 1.1, 1.1.1 numbers of a page's entries (level 2 = first digit), one per entry."""
    counters, out = {}, []
    for level, text, a in entries:
        counters[level] = counters.get(level, 0) + 1
        for deeper in [k for k in counters if k > level]:
            del counters[deeper]
        out.append(".".join(str(counters[k]) for k in sorted(counters)))
    return out


def page_block(page, title, entries, cfg, number):
    """The Markdown of one page in the sidebar. The page line is HTML (a <summary> renders no Markdown): a level-3 heading
    with the link, as GitHub's own page list shows the pages bold and larger; with badges the Markdown link [page](page)
    stands there, which the badge conversion turns into the page's file badge."""
    badges = cfg.get("sidebar_badges", False)
    numbered = cfg.get("sidebar_numbered") and number > 0             # Home carries no number
    prefix = ("%d. " % number) if numbered else ""
    head = '<h3>%s<a href="%s">%s</a></h3>' % (prefix, page, title)   # a heading: bold and larger, GitHub's link colour
    if badges == "only":
        head = "%s[%s](%s)" % (prefix, page, page)
    elif badges == "both":
        head = '<h3>%s[%s](%s) <a href="%s">%s</a></h3>' % (prefix, page, page, page, title)
    if not entries:
        return [head, ""]
    nums = numbering(entries) if numbered else [""] * len(entries)
    lines = ["<details%s>" % ("" if cfg.get("sidebar_collapsed", True) else " open"), "<summary>%s</summary>" % head, ""]
    top = min(level for level, _, _ in entries)
    for (level, text, a), n in zip(entries, nums):
        indent = "  " * (level - top)
        num = ("%d.%s " % (number, n)) if n else ""
        lines.append("%s* %s[%s](%s#%s)" % (indent, num, text, page, a))
    lines += ["</details>", ""]
    return lines


def build(wiki, cfg):
    pages = {p.stem: p for p in wiki.glob("*.md") if not p.stem.startswith("_")}
    order = [str(x) for x in (cfg.get("sidebar_order") or []) if isinstance(x, (str, int))]
    missing = [x for x in order if x not in pages]
    if missing:
        print("Sidebar: no page for %s (sidebar_order)" % ", ".join("'%s'" % x for x in missing))
    rest = sorted((s for s in pages if s not in order and s != "Home"), key=str.lower)
    names = (["Home"] if "Home" in pages else []) + [x for x in order if x in pages and x != "Home"] + rest
    max_level = int(cfg.get("sidebar_max_level", 3) or 1)
    out, number = [], 0
    for name in names:
        title, entries = outline(pages[name], max_level)
        if name == "Home":
            title = "Home"
        else:
            number += 1
        out += page_block(name, title, entries, cfg, number)
    return "\n".join(out).rstrip("\n") + "\n"


def main():
    wiki = pathlib.Path(sys.argv[1])
    cfg = load(pathlib.Path(sys.argv[2]))
    target = wiki / "_Sidebar.md"
    if target.is_file():
        print("Sidebar: _Sidebar.md of the pages folder is published as it is (wiki.json ignored for it)")
        return
    target.write_text(build(wiki, cfg), encoding="utf-8")
    print("Sidebar: _Sidebar.md generated from wiki.json")


if __name__ == "__main__":
    main()
