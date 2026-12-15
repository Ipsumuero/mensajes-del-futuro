#!/usr/bin/env python3
"""IndexNow: tell search engines (Bing, Yandex, Seznam, Naver, Yep...) which pages changed.

The key is public by design: it lives in site/<key>.txt and is served at the site root,
which proves to the engines that whoever pings owns the site. Standard library only.

  python3 tools/indexnow.py --all              # every URL in site/sitemap.xml
  python3 tools/indexnow.py --since <sha>      # only what changed between <sha> and HEAD
  python3 tools/indexnow.py --all --dry-run    # show the request, send nothing
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ENDPOINT = os.environ.get("INDEXNOW_ENDPOINT", "https://api.indexnow.org/indexnow")
UA = "rt1-indexnow/1.0"
KEY_RE = re.compile(r"^[0-9a-fA-F-]{8,128}$")
# Repository files that the site serves under another path (see tools/build_site.sh).
SERVED_AS = {
    "PROTOCOL.md": "PROTOCOL.md",
    "PROTOCOLO.md": "PROTOCOLO.md",
    "QUESTIONS.md": "QUESTIONS.md",
    "llms.txt": "llms.txt",
    "LICENSE": "LICENSE",
    "status.json": "status.json",
    "tools/rt1.py": "tools/rt1.py",
    "ledger/messages.jsonl": "ledger.jsonl",
}


def find_key():
    found = []
    for p in SITE.glob("*.txt"):
        if KEY_RE.match(p.stem) and p.read_text(encoding="utf-8").strip() == p.stem:
            found.append(p.stem)
    if len(found) != 1:
        sys.exit(f"expected exactly one IndexNow key file in site/, found {len(found)}")
    return found[0]


def sitemap_urls():
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ET.parse(SITE / "sitemap.xml")
    urls = [e.text.strip() for e in tree.getroot().findall("s:url/s:loc", ns) if e.text]
    if not urls:
        sys.exit("site/sitemap.xml has no URLs")
    return urls


def changed_paths(since):
    """Repository paths changed between `since` and HEAD, or None if that cannot be known."""
    if not since or set(since) == {"0"}:
        return None
    try:
        out = subprocess.run(["git", "diff", "--name-only", since, "HEAD"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return [line for line in out.splitlines() if line]


def site_path(repo_path, key):
    """Where a repository file is served on the site, or None if it is not (or not worth pinging)."""
    if repo_path in SERVED_AS:
        return SERVED_AS[repo_path]
    if repo_path.startswith(("uptime/", "reflexiones/")) and not repo_path.endswith(".ots"):
        return repo_path
    if repo_path.startswith("site/"):
        name = repo_path[len("site/"):]
        if name in ("_headers", ".nojekyll", f"{key}.txt") or re.match(r"google[0-9a-f]+\.html$", name):
            return None
        return "" if name == "index.html" else name
    return None


def urls_for(paths, base, key):
    urls = []
    for p in paths:
        sp = site_path(p, key)
        if sp is None:
            continue
        urls.append(base + sp)
        if p == "status.json":  # the home page shows the receiver's status
            urls.append(base)
    return list(dict.fromkeys(urls))


def key_is_live(key_url, key, wait):
    """Poll the key file until the deployed site serves it (a fresh deploy can take a minute)."""
    deadline = time.monotonic() + wait
    while True:
        try:
            req = urllib.request.Request(key_url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.read().decode("utf-8", "replace").strip() == key:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(15)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--all", action="store_true", help="ping every URL in the sitemap")
    g.add_argument("--since", metavar="SHA", help="ping only what changed between SHA and HEAD")
    ap.add_argument("--dry-run", action="store_true", help="print the request and send nothing")
    ap.add_argument("--delay", type=int, default=0, help="seconds to let the site deploy before pinging")
    ap.add_argument("--wait", type=int, default=300, help="seconds to wait for the key file to be live")
    a = ap.parse_args()

    key = find_key()
    listed = sitemap_urls()
    parts = urlsplit(listed[0])
    host, base = parts.netloc, f"{parts.scheme}://{parts.netloc}/"
    if any(urlsplit(u).netloc != host for u in listed):
        sys.exit("every sitemap URL must be on the same host")

    paths = None if a.all else changed_paths(a.since)
    if paths is not None and f"site/{key}.txt" in paths:
        paths = None  # a new key: introduce the whole site
    urls = listed if paths is None else urls_for(paths, base, key)
    if not urls:
        print("nothing on the site changed; no ping")
        return 0
    urls = urls[:10000]
    payload = {"host": host, "key": key, "keyLocation": f"{base}{key}.txt", "urlList": urls}

    if a.dry_run:
        print(json.dumps(payload, indent=2))
        return 0

    time.sleep(max(a.delay, 0))
    if not key_is_live(payload["keyLocation"], key, a.wait):
        print(f"::warning::the key file is not live yet at {payload['keyLocation']}; pinging anyway")

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except (urllib.error.URLError, OSError) as e:
        print(f"::warning::IndexNow not reached: {e}")
        return 0

    print(f"IndexNow answered HTTP {code} for {len(urls)} URL(s):")
    for u in urls:
        print("  " + u)
    if code in (200, 202):
        return 0
    if code in (400, 403, 422):  # bad request, invalid key, URLs not on the key's host
        print(f"::error::IndexNow rejected the request (HTTP {code})")
        return 1
    print(f"::warning::IndexNow answered HTTP {code}; try again later")  # 429 or a server error
    return 0


if __name__ == "__main__":
    sys.exit(main())
