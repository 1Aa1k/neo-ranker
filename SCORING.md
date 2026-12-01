# Scoring

All weights and thresholds live in `src/neo_ranker/config.toml`. Nothing here is hidden in code.

## Three views

Components are scored only from what is known; an unknown component is `n/a`, never silently 0.

| component | what it measures | source |
|---|---|---|
| reachability | NHATS minimum round-trip delta-v, linear: 1 at <= 4 km/s, 0 at >= 10 km/s | JPL NHATS |
| resource | spectral class group (see below) | SBDB SMASS/Tholen, LCDB |
| mineability | mean of the KNOWN size, spin and tumbling sub-scores | SBDB, LCDB, DAMIT, NHATS |
| confidence | weighted share of 7 key fields that rest on a measurement (0-1) | all |

Weights (a default, edit `[weights]` in config.toml): reachability 0.35, resource 0.30, mineability 0.20,
data quality 0.15. They are a judgement, not a result.

1. **Best target** = weighted mean of reachability, resource, mineability (weights 0.35/0.30/0.20, renormalised;
   confidence is excluded because it describes our knowledge, not the rock). Where resource or a mineability
   sub-score is unknown, a **neutral prior** from `[priors]` is substituted. These are population
   expectations, not data about the object, and are marked `~` in the table and listed in `priors_used`:
   - unknown resource = expected value over the NEO population: 9.8% carbonaceous, 1% metal, rest stony
     (mix from Elvis 2014, sec. 5), valued with the `[resource]` table, = about 0.29 with defaults.
   - unknown spin, unknown tumbling = 0.5 (no source in hand gives a NEO-wide distribution; this is the
     uninformative midpoint, not an estimate).
   Reachability is never filled: every ranked object has an NHATS dv.
2. **Best characterised** = old lower bound: weighted sum over all four components with unknown = 0
   (confidence included). It favours well-studied rocks (Bennu, Ryugu) by construction. Use it for "what do we
   know most about", not "what should we go to".
3. **Needs observation**: objects with no spectral class AND no spin period, with a known size score > 0,
   sorted by minimum dv ascending. These are where a telescope night (spectrum + lightcurve) moves the
   best-target score most, because both priors would be replaced by data. Column `rank_needs_observation`.

CSV/JSON/HTML carry all three ranks; the HTML has a view selector.

## Component details

**Reachability.** NHATS summary mode with dv <= 12 km/s, duration <= 450 d, stay >= 8 d, launch 2020-2045.
`min_dv` is the lowest-delta-v trajectory under those human-mission constraints, not an unmanned or
low-thrust figure. An object not in NHATS is not ranked at all (7,242 are).

**Resource.** Class groups mapped to a value. Class is taken from SBDB SMASSII, then SBDB Tholen, then
LCDB only when its source flag says observed (S, T or L; flag A = assumed from orbit group is ignored).
Compound classes (e.g. CSU) are not resolved. Unknown class gives no resource score here; best target uses the prior above.

Grounding. Source read in full: M. Elvis, "How many ore-bearing asteroids?", Planetary and Space Science 91
(2014) 20-26, arXiv:1312.4450. It supports exactly two entries and their ordering:
- carbonaceous 1.0: water ore case. About 20 wt% water expected in ~25% of carbonaceous asteroids; C-types are
  (9.8 +/- 3.3)% of NEOs after the albedo-bias correction of Stuart & Binzel (2004). Water is the ore Elvis finds
  most numerous (about 9000 water-ore NEOs vs about 10 PGM-ore NEOs, both with large stated uncertainty).
- metal 0.9: PGM ore case. M-types (Ni-Fe, a subset of X) are the richest PGM carriers; about half of IIIAB
  iron meteorites exceed ~7 ppm total PGM, comparable to the best terrestrial mines. Only ~1% of NEOs.
  Ordered just below carbonaceous because PGMs sell at ~US$50k/kg on Earth but the target class is ~10x rarer
  and Elvis's own count is ~10 objects.
The remaining values are NOT from that paper and are heuristic judgements, clearly separate from the cited two:
x_ambiguous 0.5 (M is a subset of X and X is degenerate without albedo), primitive D/P/T 0.5, stony
S-complex/K/L/Q/A 0.2, enstatite E 0.2, basaltic V 0.2. A per-class table of water or metal content for these
was not found in an open source I could read; I only read the abstract of Jedicke et al. (2018, Planet.
Space Sci. 159, 28, doi:10.1016/j.pss.2018.04.005), whose full text is paywalled, so it is not used for numbers.

**Mineability** (renormalised over known sub-scores): size 0.4, spin 0.3, tumbling 0.3.
- size: 1 for 50 m to 1 km, falling linearly in log10(D) to 0 at 10 m and 5 km.
- spin: 0.1 below the 2.2 h spin barrier (rubble piles shed material), rising to 1 at 4 h, 1 up to 60 h,
  falling to 0.5 at 500 h. Only periods with LCDB quality U >= 2- or an SBDB period are used as measured.
- tumbling: tumbling 0, possible 0.3, not flagged 1. "Not flagged" means a good-quality lightcurve exists
  and no LCDB tumbling flag; it is not proof of simple rotation.

**Data quality** (weights): diameter measured 0.2, class observed 0.2, spin measured 0.2, tumbling status
determined 0.1, DAMIT shape model 0.1, orbit condition code <= 2 0.1, albedo measured 0.1.

## Estimated fields

Every field carries a basis: `measured`, `computed`, `modeled`, `estimated` or `missing`.
- Diameter with no SBDB value: DAMIT calibrated model (modeled), else geometric mean of the NHATS size
  bounds (estimated, derived from H and an albedo range). Marked `*` in the table.
- Density: SBDB measured value if present, else class-typical bulk density from Carry (2012), Table 3
  (estimated, scatter shown; the paper notes NEAs average lower than these).
- Missing stays missing: no spin, class or shape model is invented.

## Known limits

- Weights are a default and the non-cited class values are judgement calls; tune them in config.toml and rerun `neo-ranker build`.
- Best-target ordering for unknown-class rocks depends on the neutral priors; change `[priors]` and see how much moves.
- LCDB summary is dated Oct 2023; newer lightcurves are not in it.
- MITHNEOS has no downloadable taxonomy table, so it is not used (SBDB carries SMASS and Tholen).
- Most NHATS objects are small with no class: best target scores them with priors, best characterised scores them 0.
