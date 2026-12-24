# Search quality

287 test pictures, searched with the app's own index and code: `uv run python -m eval.run_text`.
The answers in `testset/queries.json` were checked by eye.

| | Used while tuning | Fresh |
|---|---|---|
| Descriptions / absent things | 31 / 16 | 36 / 12 |
| Right picture in the top 5 | 100% | 94% (34 of 36) |
| Absent things refused | 100% | 100% |

The fresh column is the fairer one. 23 of its descriptions were written for pictures drawn at random
from those no question had used, before searching: all 23 were in the top 5, 20 came first. The other
two are refused by a hair (0.088 and 0.099 against a limit of 0.10); the right picture is still first
among "the closest pictures". Of the results called a match, 89% fit while tuning and 67% on the 13
fresh descriptions where every fitting picture is listed.

## Printed words
| | |
|---|---|
| Right picture first | 18 of 20 |
| Right picture in the top 5 | 19 of 20 |
| Words that are not in the library refused | 6 of 6 |

The miss is a neon sign in script lettering, read as "BOULEUERD". Ordinary descriptions score the
same with and without printed words. Reading takes 0.6 s per picture and under 500 MB.

## People
Four people, each named from three or four portraits, searched in 145 captioned pictures:
`uv run python -m eval.run_people`.

| | Measured | Target |
|---|---|---|
| Pictures returned that are right | 95% | 95% |
| Captioned pictures found | **64%** | 85%, **not met** |

A model seven times larger (AuraFace, Apache-2.0) finds 62% at the same correctness and misses the
same faces, so it was not adopted. Of the 106 misses, 13 are pictures with no detectable face and
21 have no face left to give the name to; captions also name people whose face is turned away or tiny.
Naming a suggested group, or confirming one more face by hand, adds examples and finds more.

## Pets
Eight known cats and dogs in 60 pictures.

| | |
|---|---|
| Pictures where the animal is noticed | 53 of 60 |
| False animals in 119 pictures without any | 0 |
| Cat or dog told correctly | 52 of 53 |
| The right name, with 3 example pictures | cats 98% right, 55% found; dogs 95% right, 35% found |

Two of the three dogs are the same breed and color, which is the hardest case. These are few animals,
so read the numbers as a rough guide.

## How "no good match" works
A raw similarity cannot tell a weak true match from a near miss. Instead we measure how far the best
picture stands out from the library's median similarity for that sentence.
- Below 0.10: no good match. The closest pictures are offered separately.
- From 75% of the best result: a strong match. From 60%: shown as "might also fit".
- Example pictures use their own values (0.20, 70%, 50%). They were chosen from the picture groups,
  where 88% of strong results showed the same subject.

## Known mistakes
- "A bowl of soup": the only bowl is dark and blurred, and is refused.
- "Dogs playing in the water": also returns dogs beside the water.
- Libraries under 20 pictures always show results, because the median is unreliable there.
