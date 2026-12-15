#!/usr/bin/env python3
"""Download the NewRecruit JSON export for every army list bundle that has a `newrecruit:` link.

A list bundle is content/armies/<army>/lists/<list>/index.md. The share link only shows the list as
text, so a headless Chrome opens it, imports it as a local (logged-out) copy, and takes the builder's
Export -> json download. The file is saved into the bundle as <list>.json.

Bundles that already hold a *.json are skipped; --force replaces their export.

Usage (from the repo root):
    tools/armylist/.venv/bin/python tools/armylist/fetch.py [--force] [army[/list] ...]

Setup: python3 -m venv tools/armylist/.venv && tools/armylist/.venv/bin/pip install -r tools/armylist/requirements.txt
Uses the installed Google Chrome; no Playwright browser download needed.
"""
import argparse
import pathlib
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARMIES = ROOT / "content" / "armies"


def newrecruit_link(index_md):
    m = re.search(r'^newrecruit:\s*"?([^"\s]+)"?\s*$', index_md.read_text(), re.M)
    return m.group(1) if m else None


def bundles(selectors):
    for index_md in sorted(ARMIES.glob("*/lists/*/index.md")):
        bundle = index_md.parent
        key = f"{bundle.parent.parent.name}/{bundle.name}"
        if selectors and not any(key == s or key.startswith(s.rstrip("/") + "/") for s in selectors):
            continue
        yield key, bundle, newrecruit_link(index_md)


def export_json(page, url, dest):
    page.goto(url, wait_until="networkidle", timeout=60000)
    page.get_by_text("Import list").click()
    page.get_by_text("Export", exact=True).first.wait_for(timeout=30000)
    page.get_by_text("Export", exact=True).first.click()
    with page.expect_download(timeout=30000) as download:
        page.get_by_text("Raw data, for other tools").click()
    download.value.save_as(dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="replace existing exports")
    ap.add_argument("only", nargs="*", help="army or army/list to limit to, e.g. necrons or necrons/1500p")
    args = ap.parse_args()

    todo = []
    for key, bundle, url in bundles(args.only):
        existing = sorted(bundle.glob("*.json"))
        if not url:
            print(f"skip  {key}: no newrecruit link")
        elif existing and not args.force:
            print(f"skip  {key}: has {existing[0].name}")
        else:
            todo.append((key, bundle, url, existing))
    if not todo:
        return 0

    failed = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for key, bundle, url, existing in todo:
            # fresh context per list: the imported copies live in the browser's local storage
            context = browser.new_context(accept_downloads=True, viewport={"width": 1300, "height": 900})
            dest = bundle / f"{bundle.name}.json"
            tmp = bundle / f".{bundle.name}.json.part"
            try:
                export_json(context.new_page(), url, tmp)
                for old in existing:
                    old.unlink()
                tmp.rename(dest)
                print(f"saved {key}: {dest.name}")
            except Exception as e:  # report and go on with the next list
                failed += 1
                tmp.unlink(missing_ok=True)
                print(f"FAIL  {key}: {url}: {e.__class__.__name__}: {str(e).splitlines()[0]}")
            finally:
                context.close()
        browser.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
