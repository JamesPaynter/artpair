# README figures, lane 1 to lane 4 (18:18, 19 Dec)

James at 18:16: the five flowcharts go in the README. Lane 1 can only push text, so the PNG files
have to be saved into the repo on the Mac. James has them in the chat. Delete this file once done.

## 1. Files, saved by James into `docs/figures/`

- `artpair-1-routes-compared.png`
- `artpair-2-big-route.png`
- `artpair-3-small-route.png`
- `artpair-4-checker.png`
- `artpair-5-other-routes.png`

## 2. Lines for the README

Under `## How Savant is used`, above the two-step table:

```
![The small route and the big route, both scored by the same check](docs/figures/artpair-1-routes-compared.png)
```

At the end of the README, above `## Where things are`:

```
## The methods, drawn

**Savant reads everything, then each pair is checked**

![Big route](docs/figures/artpair-2-big-route.png)

**Embedding search picks 40, Savant reads those**

![Small route](docs/figures/artpair-3-small-route.png)

**The check every pair goes through**

![Checker](docs/figures/artpair-4-checker.png)

**Three earlier whole-corpus designs that were stopped**

![Other routes](docs/figures/artpair-5-other-routes.png)
```

## 3. Fallback if the PNGs are not in the repo in time

GitHub draws this from text, so it needs no image file. Paste under `## How Savant is used`:

```mermaid
flowchart TD
  subgraph small["Small route: any 200K-context model can do this"]
    S1["Embedding search picks 40 of the 1,199 patents"] --> S2["Savant reads only those 40, about 130K tokens"] --> S3["Up to 3 pairs"]
  end
  subgraph big["Big route: needs the 4M-token window"]
    B1["Savant reads all 1,199 patents and the claim in one request, about 3.84M tokens"] --> B2["Up to 30 pairs, patent numbers only"]
  end
  S3 --> C["Check every pair: the two patents read in full, an exact quote for each part of the claim, quotes matched by code"]
  B2 --> C
  C --> O(["Blocking pairs: every part of the claim has a matched quote"])
```
