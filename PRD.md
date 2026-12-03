# AI Newsletter

> A colourful pixel newspaper that tells me, in plain words, what happened in AI yesterday.

| Status | Owner | Date |
|---|---|---|
| Look chosen (Broadsheet), ready to build | Pranjali | 2026-12-01 |

---

## Problem
Pranjali wants a quick morning catch-up on yesterday's AI news. Feeds are long, dry and full of jargon, so she skips them.

## Goal
One web page, read each morning in about 3 minutes, that she understands without rereading.

- [ ] Page opens with yesterday's date and 1 to 5 stories
- [ ] Every story has an icon, a headline of 8 words or fewer, 2 short lines and a "So:" line
- [ ] No sentence over 12 words; any jargon is explained in the same line
- [ ] Looks like round 2, look 3 (Broadsheet): blackletter masthead, colour boxes, pixel icons
- [ ] Works at phone width

```
morning schedule -> find yesterday's AI news -> write stories.json -> fill template -> index.html
```

## Non-goals
Email, Mac widget, accounts, comments, search, sound, archive browsing (v1).

## User stories
| As a | I want | So that | Acceptance |
|---|---|---|---|
| reader | one front-page story with a big picture | I see what matters first | 1 lead story with large icon, shown first |
| reader | 4 more short stories | I get the rest fast | 4 stories, each with icon + "So:" line |
| reader | fun corner (graveyard, weather, word, horoscope) | it feels like a paper, not a feed | 4 boxes rendered every day |
| reader | plain words | I never reread | copy passes the 12-word rule (checked by script) |
| reader | it ready each morning | I open and read | page rebuilt daily before I wake |

## Requirements
| Requirement | Priority |
|---|---|
| Template renders `stories.json` into the Broadsheet look | must |
| Daily generator writes `stories.json` from yesterday's news | must |
| Script checks word limits and flags long sentences | must |
| Icon set maps story type to pixel icon (robot, chip, bag, shield, rocket, +more) | must |
| Responsive down to 375px | must |
| Previous days kept as dated files | nice |
| Newsboy / icon animation | nice |

## Open questions
| Question | Default |
|---|---|
| Where is it hosted? | GitHub Pages (public link, chosen by user) opened in the browser; hosting added later |
| Where do stories come from? | Web search for yesterday's AI news from lab blogs and major news sites |
| How many stories? | 5 (1 lead + 4) |
| What triggers the morning build? | A scheduled task on this Mac |

---

## Addendum 2026-12-01: fact-check pipeline
Goal: no claim is published unless its exact quote is on the fetched source page. Each story has `level` (lab: all claims on a lab or government site; press: 2 different sites) and 1 to 5 claims. `verify.py` fetches and matches quotes, `build.py --strict` refuses any change since the last passing verify. A fresh checker agent reviews meaning. Fewer than 5 solid stories: publish fewer. Limits: a quote proves what a source said, not that it is true; syndicated copy can count as 2 sites; the checker agent is not a code guarantee.

---
## Addendum 2026-12-01: more items, trending, rename
- Name is now **The Daily Token** (repo and URL unchanged).
- Up to 10 mixed items. New levels: `trend` (one matched page, e.g. a GitHub repo description) and `unchecked` (viral X post, linked, labelled "Seen on X, not verified", max 3, never the lead, no numbers).
- Footer no longer claims every item is checked.
