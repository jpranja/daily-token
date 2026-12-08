#!/usr/bin/env python3
"""Run: python3 test_build.py"""
import copy, json, tempfile
from pathlib import Path
from build import build, check, claims_of

HERE = Path(__file__).parent
GOOD = json.loads((HERE / "stories.sample.json").read_text())


def bad(mutate, needle):
    d = copy.deepcopy(GOOD)
    mutate(d)
    errs = check(d)
    assert any(needle in e for e in errs), (needle, errs)


assert check(GOOD) == []
bad(lambda d: d["stories"][1].update(h="one two three four five six seven eight nine"), "over 8 words")
bad(lambda d: d["stories"][1].update(t="a b c d e f g h i j k l m."), "over 12 words")
bad(lambda d: d["stories"][2].update(icon="banana"), "icon")
bad(lambda d: d["stories"][0]["src"].update(url="javascript:alert(1)"), "https://")
bad(lambda d: d["stories"].clear(), "1 to 10")
bad(lambda d: d["stories"].extend(d["stories"]), "1 to 10")
bad(lambda d: d["stories"][0].update(w=""), "missing")
bad(lambda d: d.update(date="2 Dec"), "date")
bad(lambda d: d.update(date="2026-13-45"), "date")
bad(lambda d: d["stories"].__setitem__(0, "x"), "must be an object")
bad(lambda d: d["stories"][0].update(src="x"), "src: must be an object")

# hostile text must not close the data script
d = copy.deepcopy(GOOD)
d["stories"][0]["tag"] = "</script><img src=x onerror=alert(1)>"
with tempfile.TemporaryDirectory() as t:
    (Path(t) / "s.json").write_text(json.dumps(d))
    out = build(Path(t) / "s.json", Path(t) / "site").read_text()
    assert out.count("</script>") == 2, "data script was closed early"
    d["stories"][0]["tag"] = "<!--<script>"
    (Path(t) / "s.json").write_text(json.dumps(d))
    out = build(Path(t) / "s.json", Path(t) / "site").read_text()
    assert "<!--" not in out.split('id="data"')[1].split("</script>")[0], "html comment escape open"
    assert (Path(t) / "site" / "2026-12-02.html").exists()

# fact-check rules
bad(lambda d: d["stories"][0].pop("level"), "level")
bad(lambda d: d["stories"][0].update(level="rumour"), "level")
bad(lambda d: d["stories"][0].pop("claims"), "claims")
bad(lambda d: d["stories"][0].update(claims=d["stories"][0]["claims"] * 6), "claims")
bad(lambda d: d["stories"][0]["claims"][0].update(quote="too short"), "quote")
bad(lambda d: d["stories"][0]["claims"][0].update(url="http://example.com/x"), "https://")
bad(lambda d: d["stories"][0]["claims"].__setitem__(0, "x"), "need text")
bad(lambda d: d["stories"][0].update(src={"name": "N", "url": "https://example.com/other"}), "claim urls")
bad(lambda d: d["stories"][1]["claims"].pop(), "2 different sites")
# trend and unchecked items
bad(lambda d: d["stories"][5].update(claims=[]), "claims")
bad(lambda d: d["stories"][5].update(t="It has 900 stars."), "number 900")
bad(lambda d: d["stories"][6].update(claims=d["stories"][5]["claims"]), "no claims")
bad(lambda d: d["stories"][6]["src"].update(url="https://example.com/p"), "x.com or twitter.com")
bad(lambda d: d["stories"][6]["src"].update(url="https://x.com.evil.com/p"), "x.com or twitter.com")
bad(lambda d: d["stories"][6].update(w="It got 5000 likes."), "no numbers in unchecked")
bad(lambda d: d["stories"].insert(0, d["stories"].pop(6)), "lead cannot be unchecked")
bad(lambda d: d["stories"].__setitem__(slice(7, 7), [d["stories"][6]] * 3), "at most 3 unchecked")
bad(lambda d: d["stories"][5].update(level="rumour"), "level")
bad(lambda d: d["stories"][6].update(claims=None), "no claims")
bad(lambda d: d["stories"][6]["src"].update(url="https://evil.com\\@x.com/p"), "https://")
bad(lambda d: d["stories"][6]["src"].update(url="https://x.com@evil.com/p"), "https://")
bad(lambda d: d["stories"][6]["src"].update(name="Sam on GPT-5"), "no numbers in unchecked")
bad(lambda d: d["stories"][1].update(more="Prices rose 77 percent."), "number 77")
bad(lambda d: d["stories"][1].update(more="A b c d. E f g h. I j k l. M n o p. Q r s t."), "over 4 sentences")
bad(lambda d: d["stories"][6].update(more="It got 5000 likes."), "no numbers in unchecked")
bad(lambda d: d["stories"][0].update(t="Prices rose 40% today."), "number 40")

bad(lambda d: d["stories"][0]["claims"][0].update(url="https://example.com/x") or d["stories"][0]["src"].update(url="https://example.com/x"), "lab needs")
bad(lambda d: d["stories"][0].update(w="It costs 999 dollars."), "number 999")
bad(lambda d: d["stories"][1]["claims"].__setitem__(1, {**d["stories"][1]["claims"][1], "url": "https://news.example.com/y"}), "2 different sites")

# verify.py with a fake fetch
import verify

PAGES = {c["url"]: c["quote"] for c in __import__("build").claims_of(GOOD)}
with tempfile.TemporaryDirectory() as t:
    ev = Path(t)
    ok, _ = verify.verify(GOOD, lambda u: "<p>intro</p> " + PAGES[u].upper() + " \u2019 end", ev)  # case folded
    assert ok and json.loads((ev / "2026-12-02.json").read_text())["ok"] is True
    ok, res = verify.verify(GOOD, lambda u: "nothing here", ev)
    assert not ok and not any(r["found"] for r in res)
    def boom(u): raise OSError("down")
    ok, res = verify.verify(GOOD, boom, ev)
    assert not ok and res[0]["error"] == "down"
    for u in ("http://example.com/", "https://127.0.0.1/", "https://localhost/"):
        try:
            verify.public_https(u)
            raise SystemExit("allowed " + u)
        except ValueError:
            pass
    # github.com repo pages are read through the API: description plus README, markdown stripped
    calls = []
    def gh(u, accept=None):
        calls.append(u)
        return '{"description": "Run big models \u2014 anywhere"}' if u.endswith("/Strata") else '<p align="center"><img alt="logo"></p>\n> Note\n# Strata\nWorks on **every** [Mac](https://x.y) and `PC`.'
    txt = verify.norm(verify.fetch("https://github.com/Niko1221/Strata/", gh))
    assert "run big models - anywhere" in txt and "works on every mac and pc." in txt and "note strata" in txt, txt
    assert calls == ["https://api.github.com/repos/Niko1221/Strata", "https://api.github.com/repos/Niko1221/Strata/readme"]
    assert verify.fetch("https://github.com/trending", lambda u, a=None: "<p>page</p>").strip() == "page"  # not a repo: fetched as is
    assert verify.fetch("https://github.com/a/b/issues/1", lambda u, a=None: "<p>page</p>").strip() == "page"
    assert "secret" not in verify.page_text("<script>secret</script><p>shown</p>") and "shown" in verify.page_text("<p>shown</p>")

    # strict build needs matching, passing evidence
    src, out = Path(t) / "s.json", Path(t) / "site"
    src.write_text(json.dumps(GOOD))
    def strict_fails(needle):
        try:
            build(src, out, strict=True, evidence=ev)
        except ValueError as e:
            assert needle in str(e), str(e)
        else:
            raise SystemExit("strict build passed: " + needle)
    (ev / "2026-12-02.json").unlink()
    strict_fails("no fact-check evidence")
    verify.verify(GOOD, lambda u: "nothing", ev)
    strict_fails("failed or out of date")
    verify.verify(GOOD, lambda u: PAGES[u], ev)
    build(src, out, strict=True, evidence=ev)
    edited = copy.deepcopy(GOOD)
    edited["stories"][0]["claims"][0]["quote"] = "A brand new quote nobody verified yet."
    src.write_text(json.dumps(edited))
    strict_fails("failed or out of date")
    edited = copy.deepcopy(GOOD)
    edited["stories"][0]["t"] = "Prices fell by two million."  # text edited after verify
    src.write_text(json.dumps(edited))
    strict_fails("failed or out of date")

# archive: strict builds only; prev/next links, rebuilt older pages, archive page, bad files skipped
with tempfile.TemporaryDirectory() as t:
    site, ev, src = Path(t) / "site", Path(t) / "ev", Path(t) / "s.json"

    def issue(day, name):
        d = copy.deepcopy(GOOD)
        d["date"], d["stories"][0]["h"] = day, "Story " + name
        src.write_text(json.dumps(d))
        verify.verify(d, lambda u: " ".join(c["quote"] for c in claims_of(d)), ev)
        build(src, site, strict=True, evidence=ev)

    (Path(t) / "p.json").write_text(json.dumps(GOOD))
    build(Path(t) / "p.json", site)  # a preview build must not enter the archive
    assert not (site / "data").exists() and not (site / "archive.html").exists()
    issue("2026-12-01", "Alpha")
    issue("2026-12-02", "Beta")
    for name, raw in (("2026-12-03", b"{not json"), ("2026-12-05", b"\xff\xfe"), ("2026-12-06", b"[" * 100000),
                      ("2026-01-01", json.dumps({**GOOD, "date": "2026-12-09"}).encode())):
        (site / "data" / f"{name}.json").write_bytes(raw)  # must all be skipped
    issue("2026-12-04", "Gamma")

    def nav_of(name):
        html = (site / name).read_text().split('id="data"')[1].split("</script>")[0]
        return json.loads(html.split(">", 1)[1])["nav"]
    assert nav_of("2026-12-01.html") == {"prev": None, "next": "2026-12-02"}, nav_of("2026-12-01.html")
    assert nav_of("2026-12-02.html") == {"prev": "2026-12-01", "next": "2026-12-04"}
    assert nav_of("index.html") == {"prev": "2026-12-02", "next": None}
    arc = (site / "archive.html").read_text()
    assert arc.index("Story Gamma") < arc.index("Story Beta") < arc.index("Story Alpha")
    bad(lambda d: d.update(date="20261201"), "date")
    bad(lambda d: d.update(date="2026-W49-1"), "date")
print("all tests passed")
