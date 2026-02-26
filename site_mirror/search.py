"""Build a client-side full-text search index for the mirrored site."""

from __future__ import annotations

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from site_mirror.crawler import CrawledPage
from site_mirror.rewriter import url_to_filepath


def _extract_text(html: str) -> tuple[str, str]:
    """Return (title, body_text) from raw HTML."""
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # Remove script/style content before extracting text
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    body = soup.get_text(separator=" ", strip=True)
    # Collapse whitespace
    body = re.sub(r"\s+", " ", body).strip()
    return title, body


def build_index(pages: list[CrawledPage]) -> list[dict]:
    """Build a search index from HTML pages.

    Returns a list of dicts with keys: ``url``, ``title``, ``body``.
    Only HTML pages are indexed.
    """
    entries: list[dict] = []
    for page in pages:
        if "text/html" not in page.content_type:
            continue
        title, body = _extract_text(page.content.decode("utf-8", errors="replace"))
        local_path = url_to_filepath(page.url)
        entries.append({"url": local_path, "title": title or local_path, "body": body})
    return entries


SEARCH_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Search Mirror</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; max-width: 700px; margin: 2rem auto; padding: 0 1rem; color: #222; }
  h1 { margin-bottom: 1rem; }
  input[type=text] { width: 100%%; padding: .6rem; font-size: 1rem; border: 1px solid #ccc; border-radius: 4px; }
  .results { margin-top: 1.5rem; }
  .result { margin-bottom: 1.2rem; }
  .result a { font-size: 1.1rem; color: #1a0dab; text-decoration: none; }
  .result a:hover { text-decoration: underline; }
  .result .snippet { color: #555; font-size: .9rem; margin-top: .2rem; }
  .count { color: #666; font-size: .85rem; margin-top: .5rem; }
</style>
</head>
<body>
<h1>Search</h1>
<input type="text" id="q" placeholder="Type to search..." autofocus>
<div class="count" id="count"></div>
<div class="results" id="results"></div>
<script>
const INDEX = __INDEX_JSON__;

function search(query) {
  if (!query) return [];
  const terms = query.toLowerCase().split(/\\s+/).filter(Boolean);
  const scored = [];
  for (const entry of INDEX) {
    const haystack = (entry.title + " " + entry.body).toLowerCase();
    let score = 0;
    let matched = true;
    for (const t of terms) {
      const idx = haystack.indexOf(t);
      if (idx === -1) { matched = false; break; }
      score += (entry.title.toLowerCase().indexOf(t) !== -1) ? 10 : 1;
    }
    if (matched) scored.push({ entry, score });
  }
  scored.sort((a, b) => b.score - a.score);
  return scored.map(s => s.entry);
}

function snippet(body, query, len) {
  len = len || 160;
  const lower = body.toLowerCase();
  const idx = lower.indexOf(query.toLowerCase().split(/\\s+/)[0]);
  const start = Math.max(0, idx - 40);
  let s = body.slice(start, start + len);
  if (start > 0) s = "..." + s;
  if (start + len < body.length) s += "...";
  return s;
}

const qEl = document.getElementById("q");
const resEl = document.getElementById("results");
const countEl = document.getElementById("count");

qEl.addEventListener("input", function() {
  const q = this.value.trim();
  const hits = search(q);
  countEl.textContent = q ? hits.length + " result(s)" : "";
  resEl.innerHTML = hits.slice(0, 50).map(h =>
    '<div class="result"><a href="' + h.url + '">' + h.title + '</a>' +
    '<div class="snippet">' + snippet(h.body, q) + '</div></div>'
  ).join("");
});
</script>
</body>
</html>
"""


def generate_search_page(pages: list[CrawledPage], output_dir: Path) -> Path:
    """Build the search index and write ``search.html`` to *output_dir*.

    Returns the path to the generated file.
    """
    index = build_index(pages)
    index_json = json.dumps(index, ensure_ascii=False)
    html = SEARCH_HTML_TEMPLATE.replace("__INDEX_JSON__", index_json)

    dest = output_dir / "search.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    return dest
