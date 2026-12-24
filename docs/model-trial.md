# Model trial

Measured on 2026-12-24 on the target laptop (Ryzen 7 3700U, 5.7 GB RAM, no GPU) with 286 openly
licensed pictures. Run it again with `uv run python -m eval.trial <step>` in `backend/`.

| Task | Model | Time per picture | Peak memory | Result |
|---|---|---|---|---|
| Descriptions | SigLIP base 224, int8 | 264 ms to index, 71 ms per search | 237 MB | A right picture in the top 5 for 31 of 31 descriptions, and first for 30 |
| Faces | YuNet + SFace | about 85 ms | 347 MB | 92% of returned pictures correct, 78% of expected pictures found |
| Pets | YOLOX | 237 ms | 216 MB | No false alarms in 115 pictures without pets |

**Decision:** keep all the planned models. They run one at a time, well below the 1.2 GB target.

## What these numbers do not show
- **Descriptions:** the sentences were written after seeing the pictures, so this is an easy test.
  Ginger cats added later are not in the answer key, which explains the one description not ranked first.
- **"No good match" is not solved.** The weakest real match scores 0.061, the same as "a violin",
  which is not in the set (guitars are). A fixed cut-off cannot separate them. Next step: M3.
- **Faces are below target** (95% correct, 85% found). The names come from Commons categories, which miss
  some people and list others who are not visible. Side views and distant faces are real misses.
  The settings were also chosen on these same pictures. Next step: M4, with hand-checked names.
- **Pets:** cats were found in 20 of 30 and dogs in 8 of 10 pictures, but the groups include drawings
  and other pictures without a visible animal, so these are not true detection rates.

## Settings chosen
- Faces: detection score 0.6 at the time, 0.7 since version 1.0 (a sleeve had passed for a face); from 20 px. Going down to 0.45 found more people but dropped
  correct results from 92% to 84%.
- People: a match needs a similarity of 0.4; matches above 0.5 serve as extra references. This raised
  pictures found from 67% to 78%.
- Raised later to 0.42 and 0.6, which reaches 95% correct (see search-quality.md).
- Pets: the detector was first fed the colors in the wrong order. With that fixed, a lower limit
  (0.25) and a second, closer look when an animal shows faintly, it notices the pet in 53 of 60
  pictures instead of 39. The picture model then decides between cat and dog.
- AuraFace was tried as a larger face model and gave no better results.
