# neo-ranker

Open, reproducible ranking of near-Earth asteroids as mining and research targets. Answers "which rock
should we study or simulate first". Python 3.12, standard library only.

```
pip install -e .            # or: PYTHONPATH=src python -m neo_ranker.cli
neo-ranker fetch            # cache raw data under data/raw/ (JPL SBDB, JPL NHATS, LCDB, DAMIT)
neo-ranker rank             # out/ranking.csv, out/ranking.json
neo-ranker build            # also out/index.html (three views: best target / best characterised / needs observation)
pytest tests/test_scoring.py tests/test_parsers.py
```

Output carries diameter, density, spin period, tumbling flag, spectral class and shape-model availability,
each with a basis (measured / estimated / missing) and its source. Method: [SCORING.md](SCORING.md).
Weights: `src/neo_ranker/config.toml`. Raw downloads carry fetch dates in `data/raw/MANIFEST.json`.

Data: JPL SSD/CNEOS APIs, LCDB (Warner, Harris, Pravec), DAMIT (CC-BY-4.0). Requests use user-agent
`neo-ranker` and a 2 s delay between downloads.
