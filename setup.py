"""Minimal setup.py for site-mirror."""

from setuptools import setup, find_packages
from pathlib import Path

here = Path(__file__).parent

setup(
    name="site-mirror",
    version="0.1.0",
    description="Create complete offline mirrors of websites with working links, optimized images, and full-text search",
    long_description=(here / "README.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    author="OpenClaw",
    license="MIT",
    python_requires=">=3.10",
    packages=find_packages(),
    install_requires=[
        "httpx>=0.27,<1.0",
        "beautifulsoup4>=4.12,<5.0",
        "typer>=0.12,<1.0",
        "pillow>=10.0,<12.0",
    ],
    entry_points={
        "console_scripts": [
            "site-mirror=site_mirror.cli:app",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Topic :: Internet :: WWW/HTTP",
    ],
)
