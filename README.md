# Traffic Anomaly Detector

A network traffic anomaly detector built as a course project on the normal distribution, mean and variance. It learns what normal traffic looks like on two measurements, draws the region those measurements define, and flags every connection that falls outside it.

All Python: the window is PySide6, the plots are matplotlib.

## What it does

- Loads a traffic CSV, or the bundled sample, and takes two numeric columns plus a class column.
- Learns the mean, the spread and the covariance of the **normal** rows only.
- Draws every connection as a point, the learned normal region as a ring, and everything outside it flagged in orange.
- Shows the normal curve for each measurement along the top and the right, with the far tails tinted.
- Flags each connection with how far out it is in sigma, and explains it in plain words when you click it.
- Reports how many attacks it caught and how many normal connections it flagged by mistake, in a 2x2 table.
- A sensitivity slider moves the boundary, and the flagged count updates live.
- Independent / Linked switches between an axis-aligned region and one tilted by the covariance.

No equations on screen. The maths is in [README_AR.md](README_AR.md) (Arabic) for the discussion.

## The data

`data/traffic_sample.csv` ships with the project: 3,000 connections from **NSL-KDD**, a public intrusion-detection dataset, cut to 2,000 normal connections and 1,000 attacks at random, keeping the real attack-type mix.

Two measurements per row, both `log10` of the raw byte counts, because the raw range runs from zero to millions:

| Column | Meaning |
| --- | --- |
| `bytes_sent_log` | bytes the connection sent, log10 |
| `bytes_received_log` | bytes it received, log10 |
| `label` | `normal` or `attack` |

The app learns from the `normal` rows only, then scores every row. Any other CSV with two numeric columns and a class column works too, through **Load CSV**.

## Run it

Windows: double-click `run.bat`. The first run installs PySide6, numpy and matplotlib by itself, then the app opens.

Anywhere else:

```
pip install -r requirements.txt
python main.py
```

Needs Python 3.9 or newer. Works offline, no API keys.

## Files

| File | What it does |
| --- | --- |
| `main.py` | the window and the wiring |
| `core.py` | mean, spread, distance, CSV loading |
| `plot_panel.py` | the scatter, the region and the curves |
| `widgets.py` | cards, slider, buttons |
| `theme.py` | colours and fonts |
| `data/traffic_sample.csv` | the dataset |
| `run.bat` | Windows launcher |
| `requirements.txt` | dependencies |
| `README_AR.md` | the Arabic write-up |

## Note for the discussion

A perfect normal distribution would leave about 8.9% of normal cases outside 2.2 sigma. Real traffic here leaves 11.6%, because its tails are heavier than the curve assumes. At the default setting the app catches 89% of the attacks.
