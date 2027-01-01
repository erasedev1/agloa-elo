# AGLOA Elo

Ratings for every player AGLOA has published scores for, 1992-2026, in 14 categories, plus a 1966-1991 champions record.
Open `output/index.html`. Everything stays on this computer; it names students, so think before sharing it.

## What the archive supports
| Years | Published | Used for |
|---|---|---|
| 1966-1991 | award winners only (scans) | champions list, `data/champions_1966_1991.txt`, read by eye; no ratings |
| 1992-2006 | top 50 per game, totals | ratings, rougher |
| 2007-2015, 2019 | everyone, totals | ratings |
| 2016-2018, 2022-2026 | everyone, round scores | ratings; all model constants come from years printing the full field |
| 2020, 2021 | no tournament | |

## Method
400 points = 10:1 odds of winning one round. Each player has eight linked ratings (one per game), updated once a season
with everyone in the tournament rated at the same time. Cube games compare wins with those expected against the section (or the
division when sections aren't published). Reading games use the share of the field beaten. In 1992-2006, missing from a top-50 list
counts as mild evidence of a low finish. Division gaps, newcomer level and growth are set so no group is over- or under-rated on average.
Combined ratings weight games equally over those held that season; WFF 'N PROOF counts only for people who played it.

## Checks
- Set up on 1992-2019, then predicting 2022-2026 season by season: 73.9% of pairings right, 75.5% vs 73.0% for last year's finish on the same pairs.
- Rank agreement with official sweepstakes, 2022-2026: 0.89 to 0.97.
- Hiding everyone below 50th in 2007-2012: 0.74-0.97 correlation with full-data ratings; Seniors about 50 points low.
- Name matching tested against real IDs: finds 96.6% of links, 1.0% of its links disagree with the ID.

## Limits
- Eras are not linked. All-time lists show dominance over contemporaries, not who would win.
- Before 2016 people are matched by name, division and league, so some are split or merged. Old scans contain misread names.
- 2001 Senior Equations is only partly readable. The 1984 file has award winners for Junior only.

## Rebuild
`crawl.py`, `fetch.py` download; `old_import.py`, `modern.py`, `parse.py` import; then with `.venv/bin/python`:
`backtest.py`, `final.py`, `build.py`, `check.py`.
