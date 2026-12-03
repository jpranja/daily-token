#!/usr/bin/env python3
"""Validate stories.json, then write docs/index.html and docs/<date>.html."""
import datetime, hashlib, json, re, sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).parent
ICONS = {"robot", "chip", "bag", "shield", "rocket", "flask", "gear"}


LEVELS = {"lab", "press", "trend", "unchecked"}  # trend: one page matched; unchecked: X post, not fetched
X_HOSTS = ("x.com", "twitter.com")
MAX_STORIES, MAX_UNCHECKED = 10, 3
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUM = re.compile(r"\d+(?:[.,]\d+)*")


# lab claims must come from these sites (matches Tier 1 in sources.md)
LAB_HOSTS = ("anthropic.com", "openai.com", "deepmind.google", "blog.google", "ai.meta.com", "mistral.ai",
             "europa.eu", "whitehouse.gov", "congress.gov", "nist.gov")


def host(u):
    return (urlparse(u).hostname or "").removeprefix("www.")


def site(u):
    # shortcut: last two labels (three for co.uk style); syndicated wire copy still counts as 2 sites
    p = host(u).split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and p[-2] in ("co", "com", "org", "gov") else p[-2:])


def is_lab(u):
    return any(host(u) == h or host(u).endswith("." + h) for h in LAB_HOSTS)


def https_ok(u):
    # browsers read "\\" as "/" and "user@" as credentials; urlparse does not, so refuse both
    return isinstance(u, str) and u.startswith("https://") and "\\" not in u and "@" not in urlparse(u).netloc


def nums(s):
    return {n.replace(",", "") for n in NUM.findall(s)}


def claims_of(d):
    return [c for s in d.get("stories", []) if isinstance(s, dict) for c in s.get("claims", [])]


def content_sha(d):
    # whole page content: any edit after verify.py invalidates the evidence
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def sentences(s):
    return [x for x in re.split(r"(?<=[.!?])\s+", s.strip()) if x]


def check(d):
    errs = []

    def text(label, s, max_words=12):
        if not isinstance(s, str) or not s.strip():
            errs.append(f"{label}: missing")
            return
        for x in sentences(s):
            if len(x.split()) > max_words:
                errs.append(f"{label}: sentence over {max_words} words: {x!r}")

    def claims(label, cl, lo=1):
        if not isinstance(cl, list) or not lo <= len(cl) <= 5:
            errs.append(f"{label}: need {lo} to 5 claims")
            return []
        good = []
        for j, c in enumerate(cl):
            q = c.get("quote") if isinstance(c, dict) else None
            if not isinstance(c, dict) or not str(c.get("text", "")).strip():
                errs.append(f"{label}[{j}]: need text, quote, url")
            elif not isinstance(q, str) or not 5 <= len(q.split()) <= 60:
                errs.append(f"{label}[{j}].quote: need 5 to 60 words")
            elif not https_ok(c.get("url")):
                errs.append(f"{label}[{j}].url: must start with https://")
            else:
                good.append(c)
        return good

    def numbers_backed(label, s, good):
        have = set().union(*[nums(c["quote"]) for c in good]) if good else set()
        for n in nums(s) - have:
            errs.append(f"{label}: number {n} is not in any claim quote")

    try:
        if not DATE.fullmatch(str(d.get("date", ""))):
            raise ValueError
        datetime.date.fromisoformat(d["date"])
    except ValueError:
        errs.append("date: need a real date as YYYY-MM-DD")
    stories = d.get("stories")
    if not isinstance(stories, list) or not 1 <= len(stories) <= MAX_STORIES:
        errs.append(f"stories: need 1 to {MAX_STORIES}")
        stories = []
    levels = [s.get("level") for s in stories if isinstance(s, dict)]
    if levels[:1] == ["unchecked"]:
        errs.append("stories[0].level: the lead cannot be unchecked")
    if levels.count("unchecked") > MAX_UNCHECKED:
        errs.append(f"stories: at most {MAX_UNCHECKED} unchecked items")
    for i, s in enumerate(stories):
        p = f"stories[{i}]"
        if not isinstance(s, dict):
            errs.append(f"{p}: must be an object")
            continue
        if s.get("icon") not in ICONS:
            errs.append(f"{p}.icon: must be one of {sorted(ICONS)}")
        if not str(s.get("tag", "")).strip():
            errs.append(f"{p}.tag: missing")
        h = s.get("h")
        if not isinstance(h, str) or not h.strip():
            errs.append(f"{p}.h: missing")
        elif len(h.split()) > 8:
            errs.append(f"{p}.h: over 8 words: {h!r}")
        lv = s.get("level")
        unchecked = lv == "unchecked"
        good = [] if unchecked else claims(f"{p}.claims", s.get("claims"))
        urls = {c["url"] for c in good}
        if unchecked and s.get("claims", []) != []:
            errs.append(f"{p}.claims: unchecked items have no claims")
        if lv not in LEVELS:
            errs.append(f"{p}.level: must be one of {sorted(LEVELS)}")
        elif unchecked:
            sh = host(str((s.get("src") or {}).get("url", "")) if isinstance(s.get("src"), dict) else "")
            if not any(sh == x or sh.endswith("." + x) for x in X_HOSTS):
                errs.append(f"{p}.src.url: unchecked items must link to x.com or twitter.com")
            if NUM.search(f"{s.get('h','')} {s.get('t','')} {s.get('w','')} {s.get('tag','')} {(s.get('src') or {}).get('name','') if isinstance(s.get('src'), dict) else ''}"):
                errs.append(f"{p}: no numbers in unchecked items (they cannot be checked)")
        elif lv == "press" and len({site(u) for u in urls}) < 2:
            errs.append(f"{p}.level: press needs claims from 2 different sites")
        elif lv == "lab" and not all(is_lab(u) for u in urls):
            errs.append(f"{p}.level: lab needs every claim url on a lab or government site")
        if not unchecked:
            numbers_backed(p, f"{s.get('h','')} {s.get('t','')} {s.get('w','')}", good)
        if "more" in s:  # optional so older stored issues stay valid; DAILY.md asks for it
            text(f"{p}.more", s.get("more"))
            if len(sentences(str(s["more"]))) > 4:
                errs.append(f"{p}.more: over 4 sentences")
            if isinstance(s["more"], str) and not unchecked:
                numbers_backed(f"{p}.more", s["more"], good)
            elif isinstance(s["more"], str) and NUM.search(s["more"]):
                errs.append(f"{p}: no numbers in unchecked items (they cannot be checked)")
        text(f"{p}.t", s.get("t"))
        text(f"{p}.w", s.get("w"))
        src = s.get("src")
        if not isinstance(src, dict):
            errs.append(f"{p}.src: must be an object")
            continue
        if not str(src.get("name", "")).strip():
            errs.append(f"{p}.src.name: missing")
        if not https_ok(src.get("url")):
            errs.append(f"{p}.src.url: must start with https://")
        elif good and src["url"] not in urls:
            errs.append(f"{p}.src.url: must be one of the claim urls")
    return errs


def build(src, out, strict=False, evidence=HERE / "evidence"):
    d = json.loads(Path(src).read_text())
    errs = check(d) if isinstance(d, dict) else ["top level must be an object"]
    if errs:
        raise ValueError("\n".join(errs))
    if strict:  # only published pages go through verify.py first
        try:
            ev = json.loads((Path(evidence) / f"{d['date']}.json").read_text())
        except (OSError, json.JSONDecodeError):
            raise ValueError("no fact-check evidence: run verify.py first")
        if not isinstance(ev, dict) or ev.get("ok") is not True or ev.get("sha") != content_sha(d):
            raise ValueError("fact-check evidence is failed or out of date: rerun verify.py")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tpl = (HERE / "template.html").read_text()

    def page(x):
        # every "<" escaped: blocks "</script>" and "<!--<script>" breakouts (only occurs inside JSON strings)
        return tpl.replace("__DATA__", json.dumps(x, ensure_ascii=False).replace("<", "\\u003c"))

    if not strict:  # preview only: not stored, not in the archive
        for name in ("index", d["date"]):
            (out / f"{name}.html").write_text(page(d))
        return out / "index.html"
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / f"{d['date']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1))
    issues = {}
    for f in sorted((out / "data").glob("*.json")):  # rebuild all so older pages get a fresh "next" link
        try:
            x = json.loads(f.read_text())
            if DATE.fullmatch(f.stem) and not check(x) and x["date"] == f.stem:
                issues[f.stem] = x
        except (OSError, ValueError, RecursionError, AttributeError):
            continue  # a damaged archive file must not stop today's build
    days = sorted(issues)
    for i, day in enumerate(days):
        nav = {"prev": days[i - 1] if i else None, "next": days[i + 1] if i + 1 < len(days) else None}
        (out / f"{day}.html").write_text(page({**issues[day], "nav": nav}))
    last = days[-1]
    (out / "index.html").write_text(page({**issues[last], "nav": {"prev": days[-2] if len(days) > 1 else None, "next": None}}))
    (out / "archive.html").write_text(page({"date": last, "archive": [{"date": k, "h": issues[k]["stories"][0]["h"]} for k in reversed(days)]}))
    return out / "index.html"


if __name__ == "__main__":
    try:
        a = [x for x in sys.argv[1:] if x != "--strict"]
        print(build(a[0] if a else HERE / "stories.json", a[1] if len(a) > 1 else HERE / "docs",
                    strict="--strict" in sys.argv))
    except (ValueError, OSError, json.JSONDecodeError) as e:
        sys.exit(f"build failed:\n{e}")
