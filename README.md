# site-mirror

AI-assisted prototype &middot; [Download source](https://github.com/KyleBuildsAI/site-mirror-public/archive/refs/heads/main.zip)

Run the setup commands from the extracted project folder in a Python virtual environment.

Create complete offline mirrors of websites with working links, optimized images, and full-text search.

## Features

- **Async crawling** -- Fast, concurrent page and asset downloading via httpx
- **Link rewriting** -- Internal links are rewritten to relative file paths so the mirror works offline
- **robots.txt** -- Respects `robots.txt` by default (can be disabled)
- **URL filtering** -- Exclude pages matching regex patterns
- **Image optimization** -- Resize, compress, and optionally convert images to WebP with Pillow
- **Client-side search** -- Generate a `search.html` page with a JSON index for instant offline search
- **Configurable depth and concurrency** -- Control how deep and how fast the crawler goes

## Installation

```bash
pip install -e .
```

Or install dependencies directly:

```bash
pip install -r requirements.txt
```

## Usage

### Basic mirror

```bash
site-mirror https://example.com -o ./mirror
```

### With options

```bash
site-mirror https://docs.example.com \
  --output ./docs-mirror \
  --depth 5 \
  --concurrency 10 \
  --optimize-images \
  --webp \
  --search \
  --exclude "/api/" \
  --exclude "\.pdf$"
```

### As a Python module

```bash
python -m site_mirror https://example.com -o ./mirror
```

## CLI Reference

```
site-mirror URL [OPTIONS]

Arguments:
  URL                     Root URL of the website to mirror

Options:
  -o, --output PATH       Output directory (default: output/)
  -d, --depth INT         Maximum crawl depth (default: 3)
  --optimize-images       Resize and compress images
  --webp                  Convert images to WebP (implies --optimize-images)
  --search                Generate search.html with full-text search
  -e, --exclude TEXT      Regex pattern for URLs to skip (repeatable)
  -c, --concurrency INT   Concurrent HTTP requests (default: 5)
  --no-robots             Ignore robots.txt
  -v, --version           Show version and exit
```

## How It Works

1. **Crawl** -- Starting from the root URL, the crawler follows internal links up to the configured depth, downloading every HTML page and referenced asset (CSS, JS, images, fonts).
2. **Rewrite** -- All internal URLs in HTML and CSS are converted to relative file paths so links work when opened from the local filesystem.
3. **Save** -- Pages and assets are written to a directory tree that mirrors the original URL structure.
4. **Optimize** (optional) -- Images are resized to a max width of 1920px and compressed. WebP conversion is available.
5. **Search** (optional) -- A lightweight `search.html` page is generated with an embedded JSON index. Search runs entirely client-side with JavaScript.

## License

MIT
