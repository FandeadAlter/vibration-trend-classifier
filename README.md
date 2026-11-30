# Vibration Trend Classifier

[![make.fun · u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![rank](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/FandeadAlter/vibration-trend-classifier/rank.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![reward](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/FandeadAlter/vibration-trend-classifier/reward.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)

A vibration trend classifier for the [make.fun bounty "Vibration Trend Classification and Onset Estimation"](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08) (u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08, $20).

`main.py` (Python 3.13, standard library only) reads one irregularly sampled vibration series and classifies its trend — `sustained_rise`, `step_stable`, `spike_recovery`, `no_change`, or `insufficient_data` — and estimates the onset time of any change.

## Run it

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

`main.py` reads a UTF-8 JSON line from each `.in` file in `MAKEFUN_INPUT_DIR` (keys `timestamps` and `values`) and writes a JSON line with `label` and `onset_time` to the matching `.out` file in `MAKEFUN_OUTPUT_DIR`.

## How it works

- Work in log10 amplitude. Drop low floor readings logged during inactive periods (a large gap in the lower half of the sorted log-amplitudes marks the floor).
- Rules A/B: fewer than 15 active readings, or an active span under 14 days, is `insufficient_data`.
- Smooth with a centred rolling median — or a rolling 70th percentile when the series is strongly bimodal (recurring operating levels) — then find the split that best separates a low baseline from a higher later level.
- A late level that keeps climbing is a `sustained_rise`; a flat higher level is a `step_stable`; a middle peak that falls back toward baseline is a `spike_recovery`; no clear shift is `no_change`. A clear departure confined to the last 2–5 readings within 7 days of the end is `insufficient_data` (rule C).
- Onset is the first sustained crossing of a threshold between baseline and the new level, searched near the split (a low fraction for a rise or spike, the midpoint for a step), reported as the midpoint between the bracketing readings.

Scores 8/8 on the kit's public examples.
