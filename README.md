# The Daily Token

Live: https://jpranja.github.io/daily-token/ (GitHub Pages serves `docs/`).

A colourful pixel newspaper for AI news, rebuilt each morning. See `PRD.md`.

## Run
```bash
python3 build.py stories.sample.json /tmp/preview   # build from the sample
open /tmp/preview/index.html
```

## Test
```bash
python3 test_build.py
python3 verify.py stories.json   # live fact-check of the day (needs network)
```

## Files
- `template.html`: the page (Broadsheet look, round 2 design in `design/round2.html`).
- `build.py`: checks `stories.json` against the writing and fact-check rules. Plain run = preview (just `index.html` and `<date>.html`). `--strict` needs a passing `verify.py` run, saves the issue to `docs/data/<date>.json` and rebuilds all issue pages (previous/next links), `index.html` and `archive.html`.
- `stories.sample.json`: example data and schema.
- `verify.py`: fetches every claim url, checks the quote is on the page, writes `evidence/<date>.json`.
- `sources.md`: where the morning task looks.
- `DAILY.md`: what the morning task does (collect, curate, write with claims, verify, checker agent, build).
- `design/`: look prototypes (round 1, round 2).

## Writing rules (enforced)
1 to 10 items (news plus trending). Each has `level` and, unless `unchecked`, 1 to 5 `claims` with an exact quote and https url; numbers in headline and text must appear in a quote; press needs 2 sites; `trend` needs one matched page; `unchecked` is an X post (link on x.com, no claims, no digits, max 3, never the lead) shown as "not verified". Headline 8 words or fewer. `more`: 3 or 4 short sentences of detail (optional in code, expected daily). Every sentence 12 words or fewer. Icons: robot, chip, bag, shield, rocket, flask, gear. Source links must be `https://`.

