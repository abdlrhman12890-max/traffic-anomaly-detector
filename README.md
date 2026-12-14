# Traffic Anomaly Detector

A network traffic anomaly detector built as a course project on the normal distribution, mean and variance. It learns what normal traffic looks like on two measurements, draws the region those measurements define, and flags every connection that falls outside it.

Python standard library only: tkinter for the window, csv for the data, math for the statistics. There is nothing to install and it runs offline.

## What it does

- Loads a traffic CSV, or the bundled sample, and takes two numeric columns plus a column saying what each row really was.
- Learns the average, the spread and how the two measurements move together, from the **normal** rows only.
- Draws every connection as a point, the learned normal region as a ring, and everything outside it in orange.
- Draws the normal curve of each measurement along the top and the right edge, with the far tails tinted, so "too far out" is visible on each measurement alone.
- Click any point and the right panel shows its two values, how many sigma out it is, whether it was flagged, and a plain sentence saying why.
- The result card counts the flagged connections and reports how many attacks it caught and how many normal connections it flagged by mistake, in a 2x2 table, with a line comparing the Independent and Linked settings.
- The sensitivity slider moves the boundary and the flagged count follows live.
- Independent / Linked switches between judging each measurement on its own and judging the pair together with their covariance, which tilts the region.

The maths is written out by hand in `main.py`, and explained in [README_AR.md](README_AR.md) (Arabic) for the discussion.

## The data

`data/traffic_sample.csv` ships with the project: 3,000 connections from **NSL-KDD**, a public intrusion-detection dataset, cut to 2,000 normal connections and 1,000 attacks at random, keeping the real attack-type mix.

Two measurements per row, both `log10` of the raw byte counts, because the raw range runs from zero to millions:

| Column | Meaning |
| --- | --- |
| `bytes_sent_log` | bytes the connection sent, log10 |
| `bytes_received_log` | bytes it received, log10 |
| `label` | `normal` or `attack` |

The profile is learned from the `normal` rows only, then every row is scored. Any other CSV with two numeric columns and a class column works too, through **Load CSV**.

## Run it

Windows: double-click `run.bat`. The window opens. Nothing is installed, nothing is downloaded.

Anywhere else:

```
python main.py
```

Needs Python 3.9 or newer with tkinter, which is part of the standard library and comes with the python.org installer by default.

## Files

| File | What it does |
| --- | --- |
| `main.py` | the whole program: window, statistics, drawing |
| `data/traffic_sample.csv` | the dataset |
| `run.bat` | Windows launcher |
| `README_AR.md` | the Arabic write-up |

## Note for the discussion

At the default 2.2 sigma, a perfect bell curve would leave about 8.9% of normal cases outside the region. Real traffic here leaves 11.6%, because its tails are heavier than the curve assumes. On the bundled sample the app catches 88.6% of the attacks at that setting and flags 1,117 of the 3,000 connections.

Linked and Independent are not ranked: on this sample Independent catches 91.9% of the attacks and flags 10.8% of normal traffic, while Linked catches 88.6% and flags 11.6%. The point is that the boundary tilts, and the numbers move with it.
