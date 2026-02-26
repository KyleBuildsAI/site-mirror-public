"""Download and save assets with optional image optimisation."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from site_mirror.crawler import CrawledPage
from site_mirror.rewriter import Rewriter, url_to_filepath

# Pillow is optional -- gracefully degrade if unavailable
try:
    from PIL import Image

    HAS_PILLOW = True
except ImportError:  # pragma: no cover
    HAS_PILLOW = False

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}
MAX_IMAGE_WIDTH = 1920


def _optimise_image(
    data: bytes,
    *,
    max_width: int = MAX_IMAGE_WIDTH,
    quality: int = 80,
    convert_webp: bool = False,
) -> tuple[bytes, str]:
    """Resize and compress an image, optionally converting to WebP.

    Returns the processed bytes and the new file extension (e.g. ".webp").
    """
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is required for image optimisation")

    img = Image.open(io.BytesIO(data))

    # Resize if wider than max_width
    if img.width > max_width:
        ratio = max_width / img.width
        new_height = int(img.height * ratio)
        img = img.resize((max_width, new_height), Image.LANCZOS)

    # Determine output format
    if convert_webp:
        fmt, ext = "WEBP", ".webp"
    elif img.format and img.format.upper() in ("JPEG", "JPG"):
        fmt, ext = "JPEG", ".jpg"
    elif img.format and img.format.upper() == "PNG":
        fmt, ext = "PNG", ".png"
    else:
        fmt, ext = "WEBP", ".webp"

    buf = io.BytesIO()
    save_kwargs: dict = {"quality": quality}
    if fmt == "PNG":
        save_kwargs = {"optimize": True}
    if img.mode in ("RGBA", "P") and fmt == "JPEG":
        img = img.convert("RGB")
    img.save(buf, format=fmt, **save_kwargs)
    return buf.getvalue(), ext


def save_page(
    page: CrawledPage,
    output_dir: Path,
    rewriter: Optional[Rewriter] = None,
    *,
    optimise_images: bool = False,
    convert_webp: bool = False,
) -> Path:
    """Save a single crawled page/asset to disk.

    Parameters
    ----------
    page : CrawledPage
        The crawled resource.
    output_dir : Path
        Root mirror directory.
    rewriter : Rewriter, optional
        If provided, HTML/CSS content is rewritten before saving.
    optimise_images : bool
        Compress and resize images.
    convert_webp : bool
        Convert images to WebP format when optimising.

    Returns
    -------
    Path
        The file path where the resource was written.
    """
    rel_path = url_to_filepath(page.url)
    dest = output_dir / rel_path

    content = page.content

    # Rewrite HTML
    if rewriter and "text/html" in page.content_type:
        content = rewriter.rewrite_html(
            page.content.decode("utf-8", errors="replace"), page.url
        ).encode("utf-8")

    # Rewrite CSS
    if rewriter and "text/css" in page.content_type:
        content = rewriter.rewrite_css(
            page.content.decode("utf-8", errors="replace"), page.url
        ).encode("utf-8")

    # Image optimisation
    if optimise_images and HAS_PILLOW:
        suffix = Path(rel_path).suffix.lower()
        if suffix in IMAGE_EXTENSIONS:
            try:
                content, new_ext = _optimise_image(
                    page.content, convert_webp=convert_webp
                )
                if new_ext != suffix:
                    rel_path = str(Path(rel_path).with_suffix(new_ext))
                    dest = output_dir / rel_path
            except Exception:
                pass  # fall back to original bytes

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return dest


def save_all(
    pages: list[CrawledPage],
    output_dir: Path,
    rewriter: Optional[Rewriter] = None,
    *,
    optimise_images: bool = False,
    convert_webp: bool = False,
) -> list[Path]:
    """Save every crawled page to *output_dir* and return written paths."""
    paths: list[Path] = []
    for page in pages:
        p = save_page(
            page,
            output_dir,
            rewriter,
            optimise_images=optimise_images,
            convert_webp=convert_webp,
        )
        paths.append(p)
    return paths
