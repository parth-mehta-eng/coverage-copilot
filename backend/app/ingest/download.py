"""Download the CMS coverage exports this pipeline ingests.

Public-domain US Government data, no auth wall. Downloaded once and cached in data/raw/
(gitignored) - `make ingest` runs against these files, not the network, so ingestion stays
reproducible even if CMS's site is briefly unavailable.
"""

import sys
from pathlib import Path

import httpx

BASE_URL = "https://downloads.cms.gov/medicare-coverage-database/downloads/exports"

# NCDs cover national policy (~1MB); LCDs are contractor-specific and much larger (~30MB).
# `all_lcd.zip` / `all_article.zip` also exist but include historical/retired versions this
# pipeline doesn't use - "current" is the smallest export that still has everything active.
EXPORTS = {
    "ncd.zip": f"{BASE_URL}/ncd.zip",
    "current_lcd.zip": f"{BASE_URL}/current_lcd.zip",
}

_USER_AGENT = "Mozilla/5.0 (compatible; coverage-copilot ingestion; +https://github.com/parth-mehta-eng/coverage-copilot)"


def download_all(dest_dir: Path, force: bool = False) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []

    with httpx.Client(
        headers={"User-Agent": _USER_AGENT}, follow_redirects=True, timeout=60.0
    ) as client:
        for filename, url in EXPORTS.items():
            dest = dest_dir / filename
            if dest.exists() and not force:
                print(f"skip  {filename} (already present, pass --force to re-download)")
                downloaded.append(dest)
                continue

            print(f"fetch {filename} ...")
            with client.stream("GET", url) as response:
                response.raise_for_status()
                with dest.open("wb") as f:
                    for chunk in response.iter_bytes():
                        f.write(chunk)
            size_mb = dest.stat().st_size / 1_048_576
            print(f"  -> {dest} ({size_mb:.1f} MB)")
            downloaded.append(dest)

    return downloaded


if __name__ == "__main__":
    force = "--force" in sys.argv
    download_all(Path("data/raw"), force=force)
