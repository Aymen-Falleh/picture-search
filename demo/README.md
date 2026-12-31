# Demo video

`picture-search/picture-search.mp4` is recorded from the running app. Every search and result is real.
The library is the project's own test set: 287 openly licensed pictures ([credits](CREDITS.md)).
The people are NASA astronauts named in the pictures' captions.

Capturing full-size frames is slower than the app draws them. So the page's clock runs 6 times slower
while recording and the video plays 6 times faster; answers from the server are held back by the same
factor. Speed on screen is the speed of the app on the laptop it was built on.

## Rebuild

Needs ffmpeg, the `ndemo` screen recorder in `~/tools/ndemo` (not included here), and a **test library** on
`127.0.0.1:8020`, because `reset.mjs` deletes all named people except the two it starts with
(Victor Glover and Reid Wiseman). Do not point it at your own library.

```bash
export NDEMO_ROUTES=$PWD/demo/picture-search/session.mjs
P=$PWD/demo/picture-search

# 1. record (about 8 minutes)
~/tools/ndemo/ndemo render $P/picture-search.yaml --output $P/recording.mp4 > $P/render.log

# 2. edit: captions are in compose.mjs, trims in cut.json, the look in stage.html
cd $P && node compose.mjs --still 12,30   # single frames
node compose.mjs --recut                  # full video
```
