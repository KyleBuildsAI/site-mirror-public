"""Rewrite internal links in HTML/CSS to point to local file paths."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from urllib.parse import urlparse, unquote

from bs4 import BeautifulSoup


def url_to_filepath(url: str) -> str:
    """Convert a URL to a filesystem-safe relative file path.

    Examples
    --------
    >>> url_to_filepath("https://example.com/about")
    'about/index.html'
    >>> url_to_filepath("https://example.com/style.css")
    'style.css'
    >>> url_to_filepath("https://example.com/")
    'index.html'
    """
    parsed = urlparse(url)
    path = unquote(parsed.path).strip("/")

    if not path:
        return "index.html"

    # Sanitise characters unsafe for filesystems
    safe = re.sub(r'[<>:"|?*]', "_", path)

    # If the path has no file extension, treat it as a directory -> index.html
    posix = PurePosixPath(safe)
    if not posix.suffix:
        safe = f"{safe}/index.html"

    return safe


def _relative_path(from_file: str, to_file: str) -> str:
    """Compute the relative path from *from_file* to *to_file*.

    Both arguments are slash-separated paths relative to the mirror root.
    """
    from_parts = PurePosixPath(from_file).parent.parts
    to_parts = PurePosixPath(to_file).parts

    # Find common prefix length
    common = 0
    for a, b in zip(from_parts, to_parts):
        if a != b:
            break
        common += 1

    ups = len(from_parts) - common
    remainder = to_parts[common:]
    segments = [".."] * ups + list(remainder)
    return "/".join(segments) if segments else to_file


class Rewriter:
    """Rewrite HTML and CSS so internal URLs reference local mirror paths.

    Parameters
    ----------
    known_urls : set[str]
        The full set of URLs that were successfully crawled.  Only links
        pointing to known URLs are rewritten; others are left as-is.
    """

    def __init__(self, known_urls: set[str]) -> None:
        self._map: dict[str, str] = {}
        for url in known_urls:
            self._map[url] = url_to_filepath(url)

    def _rewrite_attr(self, tag, attr: str, page_url: str) -> None:
        """Rewrite a single tag attribute if it maps to a known URL."""
        from urllib.parse import urljoin

        raw = tag.get(attr)
        if not raw or raw.startswith(("data:", "javascript:", "mailto:", "#")):
            return

        absolute = urljoin(page_url, raw).split("#")[0].rstrip("/")
        # Try with and without trailing slash normalisation
        local = self._map.get(absolute)
        if local is None:
            # Try adding trailing-slash variant
            local = self._map.get(absolute + "/")
        if local is None:
            return

        page_local = self._map.get(page_url.rstrip("/"), url_to_filepath(page_url))
        tag[attr] = _relative_path(page_local, local)

    def rewrite_html(self, html: str, page_url: str) -> str:
        """Return *html* with internal links rewritten to local paths."""
        soup = BeautifulSoup(html, "html.parser")

        for tag in soup.find_all("a"):
            self._rewrite_attr(tag, "href", page_url)
        for tag in soup.find_all("link"):
            self._rewrite_attr(tag, "href", page_url)
        for tag in soup.find_all(["script", "img", "source", "video", "audio"]):
            self._rewrite_attr(tag, "src", page_url)
        for tag in soup.find_all("img"):
            srcset = tag.get("srcset")
            if srcset:
                # Simplified srcset handling -- rewrite each candidate
                parts = []
                for entry in srcset.split(","):
                    entry = entry.strip()
                    if not entry:
                        continue
                    tokens = entry.split()
                    if tokens:
                        from urllib.parse import urljoin as _uj

                        abs_url = _uj(page_url, tokens[0]).split("#")[0].rstrip("/")
                        local = self._map.get(abs_url)
                        if local:
                            page_local = self._map.get(
                                page_url.rstrip("/"), url_to_filepath(page_url)
                            )
                            tokens[0] = _relative_path(page_local, local)
                    parts.append(" ".join(tokens))
                tag["srcset"] = ", ".join(parts)

        return str(soup)

    def rewrite_css(self, css: str, page_url: str) -> str:
        """Return *css* with ``url(...)`` references rewritten to local paths."""
        from urllib.parse import urljoin as _uj

        def _replace(match: re.Match) -> str:  # type: ignore[type-arg]
            raw_url = match.group(1).strip("'\"")
            if raw_url.startswith("data:"):
                return match.group(0)
            abs_url = _uj(page_url, raw_url).split("#")[0].rstrip("/")
            local = self._map.get(abs_url)
            if local is None:
                return match.group(0)
            page_local = self._map.get(
                page_url.rstrip("/"), url_to_filepath(page_url)
            )
            return f'url("{_relative_path(page_local, local)}")'

        return re.sub(r"url\(([^)]+)\)", _replace, css)
