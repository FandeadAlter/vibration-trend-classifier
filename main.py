"""Vibration trend classification and onset estimation.

Reads an irregularly sampled vibration series (JSON line with
`timestamps` and `values`) and writes {"label", "onset_time"}.

Method (log10 amplitude, stdlib only):
  1. Drop low floor readings logged during inactive periods: if the
     sorted log-amplitudes show a large gap in their lower half, the
     readings below it are floor.
  2. Rules A/B: fewer than 15 active readings, or an active span
     under 14 days, is insufficient_data.
  3. Smooth with a centred rolling median (or a rolling 70th
     percentile when the series is strongly bimodal, i.e. recurring
     operating levels), then find the split that best separates a
     low baseline from a higher later level.
  4. A large late level that keeps climbing is a sustained_rise; a
     flat higher level is a step_stable; a middle peak that falls
     back toward baseline is a spike_recovery; no clear shift is
     no_change. A clear departure confined to the last 2-5 readings
     within 7 days of the end is insufficient_data (rule C).
  5. Onset is the first sustained crossing of a level threshold
     between baseline and the new level (a low fraction for a rise
     or spike, the midpoint for a step), reported as the midpoint
     between the bracketing readings.
"""

import json
import math
import os
import statistics as st


def median(a):
    return st.median(a)


def q70(a):
    s = sorted(a)
    return s[int(0.7 * (len(s) - 1))]


def floor_filter(t, y):
    """Drop low floor readings separated by a large log-gap."""
    s = sorted(y)
    n = len(s)
    gap, cut = 0.0, None
    for i in range(n - 1):
        if i < int(0.6 * n):
            g = s[i + 1] - s[i]
            if g > gap:
                gap, cut = g, (s[i] + s[i + 1]) / 2.0
    if gap > 0.4:
        return [(tt, yy) for tt, yy in zip(t, y) if yy > cut]
    return list(zip(t, y))


def rolling(a, win, fn):
    h = win // 2
    n = len(a)
    return [fn(a[max(0, j - h):min(n, j + h + 1)]) for j in range(n)]


def first_cross(s, ta, thr, sustain=3):
    """First index whose smoothed value exceeds thr, sustained."""
    for j in range(len(s) - sustain + 1):
        if all(s[j + m] > thr for m in range(sustain + 1)):
            return j
    return None


def cross_near(s, ta, thr, anchor, lo=20, hi=25, sustain=3):
    """First sustained crossing near an anchor index (split/peak).

    Searching the whole series lets early glitches or cycle peaks
    trigger a crossing long before the real change; the change must
    sit close to its split or peak.
    """
    start = max(0, anchor - lo)
    stop = min(len(s) - sustain, anchor + hi)
    for j in range(start, stop + 1):
        if all(s[j + m] > thr for m in range(sustain + 1)):
            return j
    return first_cross(s, ta, thr, sustain)


def onset_at(ta, j):
    if j is None:
        return None
    if j == 0:
        return ta[0]
    return (ta[j - 1] + ta[j]) / 2.0


def classify(t, v):
    y = [math.log10(max(x, 1e-12)) for x in v]
    act = floor_filter(t, y)
    ta = [a for a, _ in act]
    ya = [b for _, b in act]
    n = len(ya)
    if n < 15:
        return "insufficient_data", None
    if ta[-1] - ta[0] < 14:
        return "insufficient_data", None

    # Bimodal series (recurring operating levels) -> track the upper
    # level; otherwise track the plain median level.
    qs = sorted(ya)
    iqr = qs[int(0.75 * (n - 1))] - qs[int(0.25 * (n - 1))]
    if iqr > 0.3:
        s = rolling(ya, 9, q70)
    else:
        s = rolling(ya, 7, median)

    k0 = max(3, n // 5)
    base = median(s[:k0])
    end = median(s[-k0:])

    # Best split: pre/post medians, needs >=6 readings before spanning
    # >=10 days and >=7 after spanning >=14 days.
    best = None
    for k in range(6, n - 6):
        if ta[k - 1] - ta[0] < 10 or ta[-1] - ta[k] < 14:
            continue
        d = median(s[k:]) - median(s[:k])
        score = d * (min(k, n - k) ** 0.5)
        if best is None or score > best[0]:
            best = (score, k, d)
    if best is None:
        return "no_change", None
    _, k, d = best
    post = s[k:]
    p1 = median(post[:max(1, len(post) // 3)])
    p3 = median(post[-max(1, len(post) // 3):])
    post_level = median(post)

    # Rule C: a clear departure confined to the last 2-5 active
    # readings, ending within 7 days, is not a confirmed change.
    j0 = first_cross(s, ta, base + 0.15, sustain=1)
    if j0 is not None and 2 <= n - j0 <= 5:
        if ta[-1] - (ta[j0 - 1] + ta[j0]) / 2.0 < 7:
            return "insufficient_data", None

    if d < 0.06:
        return "no_change", None

    # Peak level (7-reading window medians) for spike detection.
    win_med = [median(s[j:j + 7]) for j in range(max(1, n - 6))]
    peak = max(win_med)
    peak_i = win_med.index(peak)
    peak_t = ta[min(peak_i + 3, n - 1)]

    if (peak - base > 0.22 and end - base < 0.7 * (peak - base)
            and peak_t < ta[-1] - 7):
        j = cross_near(s, ta, base + 0.6 * (peak - base),
                       min(peak_i + 3, n - 1))
        return "spike_recovery", onset_at(ta, j)
    if p3 - p1 > 0.15:
        j = cross_near(s, ta, base + 0.12 * (end - base), k)
        return "sustained_rise", onset_at(ta, j)
    j = cross_near(s, ta, base + 0.45 * (post_level - base), k)
    return "step_stable", onset_at(ta, j)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as f:
            data = json.loads(f.readline())
        label, onset = classify(data["timestamps"], data["values"])
        out = {"label": label, "onset_time": onset}
        stem = name[:-3]
        with open(os.path.join(out_dir, stem + ".out"), "w",
                  encoding="utf-8") as f:
            f.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
