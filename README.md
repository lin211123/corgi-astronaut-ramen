# Corgi Astronaut Slurping Ramen in Zero Gravity

![Competition](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)
![Rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/lin211123/corgi-astronaut-ramen/rank.svg)
![Reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/lin211123/corgi-astronaut-ramen/reward.svg)

Entry for the make.fun bounty [Corgi Astronaut Slurping Ramen in Zero Gravity](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8).

## What it does

`main.py` is a single-file, Python-standard-library-only program that
procedurally draws the whole scene pixel by pixel — a cheerful corgi in a
tiny astronaut suit and glass helmet bubble, floating beside a round
spacecraft window overlooking Earth, happily slurping instant ramen with
chopsticks while broth droplets, spring onions, a fried egg and a stray
fish cake drift around in zero gravity.

It uses small signed-distance raster helpers (circles, ellipses, rounded
rectangles, thick strokes, polygons and arcs) with anti-aliased edges,
then encodes the result as a PNG with `zlib`/`struct` and writes it to
`/output/entry.png` (exactly 1024×1024, well under 1 MiB).

Run it with:

```sh
python3 main.py
```
