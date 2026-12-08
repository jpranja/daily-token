#!/usr/bin/env python3
"""Fetch every claim url and check its quote is on the page. Writes evidence/<date>.json.
Run: python3 verify.py [stories.json]   (exit 1 if any claim fails)"""
import datetime, ipaddress, json, re, socket, sys, unicodedata, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

from build import HERE, check, claims_of, content_sha

MAX_BYTES = 3_000_000
GH_REPO = re.compile(r"https://github\.com/([\w.-]+)/([\w.-]+?)/?")


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip, self.parts = 0, []

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style") and self.skip > 0

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        s = s.replace(a, b)
    return " ".join(s.split()).casefold()


def page_text(html):
    p = Text()
    p.feed(html)
    return " ".join(p.parts)


def public_https(url):
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname:
        raise ValueError("not https")
    for a in socket.getaddrinfo(u.hostname, 443):
        if not ipaddress.ip_address(a[4][0]).is_global:
            raise ValueError("private address")


class Safe(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_https(newurl)  # every hop must be https and public
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, accept=None):
    """Return the body as text, or raise. shortcut: plain GET, no JavaScript; pages that need JS fail, add a text source."""
    public_https(url)
    h = {"User-Agent": "DailyTokenChecker/1.0", **({"Accept": accept} if accept else {})}
    with urllib.request.build_opener(Safe).open(urllib.request.Request(url, headers=h), timeout=20) as r:
        raw = r.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("page too large")
        return raw.decode(r.headers.get_content_charset() or "utf-8", "replace")


def markdown_text(md):
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)  # [text](link) and images keep only their text
    return page_text(re.sub(r"[*`]|^[ \t]*[#>]+", "", md, flags=re.M))  # keep inline HTML tags intact


def fetch(url, get=get):
    """Return page text, or raise. A github.com repo page is read through the GitHub API instead:
    the cloud sandbox gets 403 from github.com, and the API holds the same description and README."""
    m = GH_REPO.fullmatch(url)
    if not m:
        return page_text(get(url))
    api = f"https://api.github.com/repos/{m[1]}/{m[2]}"
    desc = json.loads(get(api)).get("description") or ""
    return desc + " " + markdown_text(get(api + "/readme", "application/vnd.github.raw"))


def verify(d, get=fetch, evidence=HERE / "evidence"):
    pages, results = {}, []
    for c in claims_of(d):
        u = c["url"]
        if u not in pages:
            try:
                pages[u] = norm(get(u))
            except Exception as e:  # any failure counts as not verified
                pages[u] = e
        p = pages[u]
        found = isinstance(p, str) and norm(c["quote"]) in p
        results.append({"url": u, "quote": c["quote"], "found": found,
                        "error": None if isinstance(p, str) else str(p)})
    ok = all(r["found"] for r in results)
    out = Path(evidence)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{d['date']}.json").write_text(json.dumps(
        {"date": d["date"], "ok": ok, "sha": content_sha(d),
         "checked_at": datetime.datetime.now().isoformat(timespec="seconds"), "results": results}, indent=1))
    return ok, results


if __name__ == "__main__":
    try:
        d = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "stories.json").read_text())
        errs = check(d) if isinstance(d, dict) else ["top level must be an object"]
        if errs:
            sys.exit("verify failed:\n" + "\n".join(errs))
        ok, res = verify(d)
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"verify failed:\n{e}")
    for r in res:
        if not r["found"]:
            print(f"NOT FOUND {r['url']}: {r['error'] or 'quote missing'}\n  quote: {r['quote']!r}")
    print("ok" if ok else "FAILED")
    sys.exit(0 if ok else 1)
