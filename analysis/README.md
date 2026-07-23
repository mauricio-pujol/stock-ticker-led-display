# Z-score analysis

Exhaustive analysis of the USD/CLP cheap/expensive **z-score** indicator used
by the LED display. It reuses the exact same z-score definition
(`indicators.zscore`) so the findings match what the panel shows.

## Run

```bash
pip install -r analysis/requirements.txt   # matplotlib (pandas/numpy come with yfinance)
python analysis/zscore_analysis.py --years 5
```

Figures are written to `analysis/output/` (git-ignored):

| File | What it shows |
|---|---|
| `price_and_z.png` | Price and rolling z-score (blue = cheap, orange = expensive) |
| `z_distribution.png` | How often the price sits in each cheap/expensive zone |
| `window_compare.png` | z-score sensitivity across 20 / 60 / 120-day windows |
| `forward_returns.png` | **Does a low z actually precede USD gains?** Forward-return by z bucket + a z-vs-return scatter with correlation |

The console also prints the mean forward return of USD for each z category and
horizon (5 / 20 / 60 trading days) — the quantitative test of whether "buy when
cheap" has an edge for this pair.
