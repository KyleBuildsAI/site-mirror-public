"""Async recursive website crawler using httpx."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup


@dataclass
class CrawledPage:
    """Represents a single crawled resource."""

    url: str
    content: bytes
    content_type: str
    links: list[str] = field(default_factory=list)


def _normalise_url(url: str) -> str:
    """Strip fragments and trailing slashes for deduplication."""
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


class Crawler:
    """Async recursive website crawler.

    Parameters
    ----------
    start_url : str
        The root URL to begin crawling from.
    max_depth : int
        Maximum link-follow depth (0 = start page only).
    concurrency : int
        Number of simultaneous HTTP requests.
    exclude_patterns : list[str]
        Regex patterns; matching URLs are skipped.
    respect_robots : bool
        Whether to obey robots.txt directives.
    """

    USER_AGENT = "site-mirror/0.1"
    ASSET_EXTENSIONS = re.compile(
        r"\.(css|js|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|eot|otf)$", re.I
    )

    def __init__(
        self,
        start_url: str,
        *,
        max_depth: int = 3,
        concurrency: int = 5,
        exclude_patterns: Optional[list[str]] = None,
        respect_robots: bool = True,
    ) -> None:
        self.start_url = start_url.rstrip("/")
        self.max_depth = max_depth
        self.concurrency = concurrency
        self.exclude_patterns = [
            re.compile(p) for p in (exclude_patterns or [])
        ]
        self.respect_robots = respect_robots

        parsed = urlparse(self.start_url)
        self.base_netloc = parsed.netloc
        self.base_scheme = parsed.scheme

        self._visited: set[str] = set()
        self._results: list[CrawledPage] = []
        self._semaphore: asyncio.Semaphore = asyncio.Semaphore(concurrency)
        self._robot_parser: Optional[RobotFileParser] = None

    # ------------------------------------------------------------------
    # robots.txt
    # ------------------------------------------------------------------

    async def _load_robots(self, client: httpx.AsyncClient) -> None:
        if not self.respect_robots:
            return
        robots_url = f"{self.base_scheme}://{self.base_netloc}/robots.txt"
        try:
            resp = await client.get(robots_url, timeout=10)
            if resp.status_code == 200:
                rp = RobotFileParser()
                rp.parse(resp.text.splitlines())
                self._robot_parser = rp
        except httpx.HTTPError:
            pass  # no robots.txt or unreachable

    def _allowed_by_robots(self, url: str) -> bool:
        if self._robot_parser is None:
            return True
        return self._robot_parser.can_fetch(self.USER_AGENT, url)

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------

    def _is_internal(self, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.netloc == self.base_netloc

    def _is_excluded(self, url: str) -> bool:
        return any(p.search(url) for p in self.exclude_patterns)

    def _should_crawl(self, url: str) -> bool:
        return (
            self._is_internal(url)
            and not self._is_excluded(url)
            and self._allowed_by_robots(url)
        )

    # ------------------------------------------------------------------
    # Link extraction
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_links(base_url: str, html: str) -> list[str]:
        soup = BeautifulSoup(html, "html.parser")
        urls: list[str] = []
        for tag in soup.find_all(["a", "link", "script", "img"]):
            attr = "href" if tag.name in ("a", "link") else "src"
            raw = tag.get(attr)
            if raw and not raw.startswith(("data:", "javascript:", "mailto:", "#")):
                absolute = urljoin(base_url, raw)
                urls.append(_normalise_url(absolute))
        return urls

    # ------------------------------------------------------------------
    # Fetching
    # ------------------------------------------------------------------

    async def _fetch(
        self, client: httpx.AsyncClient, url: str, depth: int
    ) -> None:
        norm = _normalise_url(url)
        if norm in self._visited:
            return
        self._visited.add(norm)

        async with self._semaphore:
            try:
                resp = await client.get(url, follow_redirects=True, timeout=30)
                resp.raise_for_status()
            except (httpx.HTTPError, httpx.InvalidURL):
                return

        content_type = resp.headers.get("content-type", "")
        links: list[str] = []

        if "text/html" in content_type:
            links = self._extract_links(url, resp.text)

        page = CrawledPage(
            url=url,
            content=resp.content,
            content_type=content_type.split(";")[0].strip(),
            links=links,
        )
        self._results.append(page)

        if depth >= self.max_depth:
            return

        tasks: list[asyncio.Task] = []  # type: ignore[type-arg]
        for link in links:
            if self._should_crawl(link) and _normalise_url(link) not in self._visited:
                tasks.append(asyncio.create_task(self._fetch(client, link, depth + 1)))
        if tasks:
            await asyncio.gather(*tasks)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def crawl(self) -> list[CrawledPage]:
        """Run the crawl and return all discovered pages/assets."""
        async with httpx.AsyncClient(
            headers={"User-Agent": self.USER_AGENT},
            follow_redirects=True,
        ) as client:
            await self._load_robots(client)
            await self._fetch(client, self.start_url, 0)
        return self._results
