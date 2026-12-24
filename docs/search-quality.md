# Search quality

286 test pictures, scored with the app's own search code: `uv run python -m eval.run_search`.
The answers in `testset/queries.json` were checked by eye.

| | Used while tuning | Written after tuning |
|---|---|---|
| Descriptions / absent things | 31 / 16 | 13 / 12 |
| Right picture in the top 5 | 100% | 92% |
| Strong results that are correct | 91% | 75% |
| Right pictures shown | 99% | 87% |
| Absent things refused | 100% | 92% |

The second column is the fairer one. It is still small: one query is 8%.

## How "no good match" works
A raw similarity cannot tell a weak true match from a near miss. Instead we measure how far the best
picture stands out from the library's median similarity for that sentence.
- Below 0.10: no good match. The closest pictures are offered separately.
- From 75% of the best result: a strong match. From 60%: shown as "might also fit".
- Example pictures use their own values (0.20, 70%, 50%). They were chosen from the picture groups,
  where 88% of strong results showed the same subject.

## Known mistakes
- "A bowl of soup": the only bowl is dark and blurred, and is refused.
- "A plate of spaghetti": not in the set, but something similar is shown.
- "Dogs playing in the water": also returns dogs beside the water.
- Libraries under 20 pictures always show results, because the median is unreliable there.
