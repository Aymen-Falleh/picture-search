# Search quality

287 test pictures, searched with the app's own index and code: `uv run python -m eval.run_text`.
The answers in `testset/queries.json` were checked by eye.

| | Used while tuning | Fresh |
|---|---|---|
| Descriptions / absent things | 31 / 16 | 36 / 12 |
| Right picture in the top 5 | 100% | 97% (35 of 36) |
| Absent things refused | 100% | 83% (10 of 12) |

23 of the fresh descriptions were written for pictures drawn at random from those no question had
used, before searching. The "no good match" limit was later adjusted with all of these questions in
view, so even the fresh column is now a little optimistic. Of the results called a match, 93% fit
while tuning and 77% on the 13 fresh descriptions where every fitting picture is listed.

## One or two words
| | |
|---|---|
| "a dog", "snow", "a chart"… answered | 16 of 16 |
| First five results right | 98% |
| Absent things refused | 25 of 28 |

The first version refused many of these. In random libraries of 45 pictures it answered only 36% of
one-word searches; the current score answers about 80%.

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
| Captioned pictures found | **63%** | 85%, **not met** |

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
Each picture gets its similarity to the sentence, minus 0.35 × the library's median similarity.
- Below 0.072: no good match. The closest pictures are offered separately.
- From 72% of the best result: a strong match. From 60%: shown as "might also fit".
- The limit is a trade: about 1 absent thing in 10 shows near misses instead of a refusal. Refusing
  "a dog" when there are dogs is worse.
- Example pictures are compared by how far they stand out from the median (0.20, 70%, 50%). In the
  picture groups, 88% of strong results showed the same subject.

## Known mistakes
- "A bowl of soup": the only bowl is dark and blurred, and is refused.
- "Dogs playing in the water": also returns dogs beside the water.
- Searching by example in a library under 20 pictures always shows results.
