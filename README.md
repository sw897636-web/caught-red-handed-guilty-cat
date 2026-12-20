# Caught Red-Handed: The Guilty Cat

[![make.fun bounty](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/sw897636-web/caught-red-handed-guilty-cat/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/sw897636-web/caught-red-handed-guilty-cat/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

An entry for the make.fun bounty "Caught Red-Handed: The Guilty Cat".

`main.py` is a pure-standard-library cartoon renderer: it draws the scene
with scanline span fills on a 2x supersampled canvas, box-downsamples to
1024x1024, and encodes the PNG by hand with `zlib` and `struct` only, so
it runs on a bare Python with no Pillow or numpy. It writes the picture to
`$MAKEFUN_OUTPUT_DIR/entry.png`, defaulting to `/output/entry.png`.

The frame: an orange tabby caught under a hanging lamp at the exact
moment of the crime. One paw is still hooked over the rim of the tipped
red mug, coffee is still arcing into the puddle, steam is still rising,
and wet paw prints trail back to the cat. The other paw is up in the
universal "wasn't me" gesture, pupils slid sideways toward the mug,
sweat flying, beside a propped-up sign that reads NOT ME and a toy mouse
flat on its back taking the fall.

Run it with:

```bash
python3 -P -s main.py
```
