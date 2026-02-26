"""Typer CLI for site-mirror."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer

from site_mirror import __version__
from site_mirror.assets import save_all
from site_mirror.crawler import Crawler
from site_mirror.rewriter import Rewriter
from site_mirror.search import generate_search_page

app = typer.Typer(
    name="site-mirror",
    help="Create complete offline mirrors of websites.",
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"site-mirror {__version__}")
        raise typer.Exit()


@app.command()
def mirror(
    url: str = typer.Argument(..., help="Root URL of the website to mirror."),
    output: Path = typer.Option(
        Path("output"),
        "-o",
        "--output",
        help="Directory to write the mirror into.",
    ),
    depth: int = typer.Option(3, "--depth", "-d", help="Maximum crawl depth."),
    optimize_images: bool = typer.Option(
        False,
        "--optimize-images",
        help="Resize and compress downloaded images.",
    ),
    webp: bool = typer.Option(
        False,
        "--webp",
        help="Convert optimised images to WebP format (implies --optimize-images).",
    ),
    search: bool = typer.Option(
        False,
        "--search",
        help="Generate a client-side search.html page.",
    ),
    exclude: Optional[list[str]] = typer.Option(
        None,
        "--exclude",
        "-e",
        help="Regex pattern(s) for URLs to skip (repeatable).",
    ),
    concurrency: int = typer.Option(
        5,
        "--concurrency",
        "-c",
        help="Number of concurrent HTTP requests.",
    ),
    no_robots: bool = typer.Option(
        False,
        "--no-robots",
        help="Ignore robots.txt restrictions.",
    ),
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-v",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """Mirror a website for offline browsing."""
    if webp:
        optimize_images = True

    typer.echo(f"Crawling {url} (depth={depth}, concurrency={concurrency}) ...")

    crawler = Crawler(
        url,
        max_depth=depth,
        concurrency=concurrency,
        exclude_patterns=exclude or [],
        respect_robots=not no_robots,
    )
    pages = asyncio.run(crawler.crawl())
    typer.echo(f"Crawled {len(pages)} resource(s).")

    if not pages:
        typer.echo("Nothing to save.", err=True)
        raise typer.Exit(code=1)

    # Build URL rewriter
    known_urls = {p.url for p in pages}
    rewriter = Rewriter(known_urls)

    # Save everything
    output.mkdir(parents=True, exist_ok=True)
    written = save_all(
        pages,
        output,
        rewriter,
        optimise_images=optimize_images,
        convert_webp=webp,
    )
    typer.echo(f"Saved {len(written)} file(s) to {output}/")

    # Optional search page
    if search:
        sp = generate_search_page(pages, output)
        typer.echo(f"Search page written to {sp}")

    typer.echo("Done.")
