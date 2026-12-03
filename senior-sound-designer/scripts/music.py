"""Music helpers: bar math, tempo/key estimates, bar-exact loops, long loops, layer matching. Stdlib + ffmpeg.

    mu = load('music')
    mu.loop_sec(16, 100)                      # 16 bars of 4/4 at 100 BPM = 38.4 s
    mu.tempo(a)                               # {'bpm', 'conf', 'alt', 'windows': [...] }  (estimate - check by ear)
    mu.key(a)                                 # {'key': 'D minor', 'score', 'alt'}          (estimate)
    a = mu.fit_tempo(a, 98.2, 100)            # pitch-kept stretch so the take sits exactly on the grid
    lp = mu.bar_loop(a, 100, 16)              # crop 16 bars (+1 bar crossfade) -> seamless, bar-exact loop
    long = mu.stitch([a, b], xfade=2.0)       # equal-power crossfade concat (takes of one prompt/seed family)
    mu.extend(src, out, total=90, prompt=..)  # continue a generation past one canvas (sa3 continuation)
    mu.layer(src, out, prompt=.., strength=.55) # sibling layer by audio-to-audio: same length/tempo/key/phase
    mu.sync(a, b), mu.harmony(a, b)           # are two layers phase-locked / in the same harmony?
    mu.check_loop(path, bpm, bars)            # loop QA (length, seam, edge energy, tempo); mu.seam_png(path, png)
    mu.guide(melody, bpm, chords)             # synth sketch of a motif -> init for audio-to-audio (themes)
See reference/music.md.

CLI:  python music.py <wav...>   -> tempo + key estimate per file
"""
import math
import sys
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio as au  # noqa: E402

NOTES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
# Krumhansl-Kessler key profiles
MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def bar_sec(bpm, beats=4):
    return 60.0 * beats / bpm


def loop_sec(bars, bpm, beats=4):
    return bars * bar_sec(bpm, beats)


def _mono(a, sr):
    return au.conform(au.conform(a, sr=sr), ch=1)


# ---------------------------------------------------------------- analysis (estimates, not ground truth)
def _flux(a, hop=0.005):
    """Onset strength: summed log-energy rises in 3 bands (kick/bass, mids, hats/transients)."""
    m = _mono(a, 8000)
    n = int(m.sr * hop)
    tot = None
    for chain in ([('lp', 200, 4)], [('hp', 200, 4), ('lp', 1500, 4)], [('hp', 1500, 4)]):
        d = au.fx(m, chain).data
        e = [math.log(1e-7 + sum(x * x for x in d[i:i + n]) / n) for i in range(0, len(d) - n, n)]
        f = [max(0.0, e[i] - e[i - 1]) for i in range(1, len(e))]
        tot = f if tot is None else [x + y for x, y in zip(tot, f)]
    mu = sum(tot) / max(1, len(tot))
    return [x - mu for x in tot], hop


def _acf_bpm(f, hop, lo, hi):
    lags = range(int(60 / hi / hop), int(60 / lo / hop) + 2)
    n = len(f)
    ac = {L: sum(f[i] * f[i + L] for i in range(n - L)) / (n - L)
          for L in range(lags[0], min(n - 1, 2 * lags[-1] + 2))}
    # comb: a real beat period also correlates at 2x; neighbours absorb sub-frame jitter
    g = lambda L: max(ac.get(L - 1, 0), ac.get(L, 0), ac.get(L + 1, 0))  # noqa: E731
    sc = {L: ac[L] + 0.5 * g(2 * L) for L in lags if L in ac}
    best = max(sc, key=sc.get)
    a, b, c = sc.get(best - 1, sc[best]), sc[best], sc.get(best + 1, sc[best])
    off = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0   # parabolic sub-frame peak
    mean = sum(abs(v) for v in sc.values()) / len(sc)
    alt = sorted(((sc[L], round(60 / (L * hop), 1)) for L in sc if abs(L - best) > 3), reverse=True)[:2]
    return 60 / ((best + off) * hop), (b / mean if mean else 0.0), [x[1] for x in alt]


def tempo(a, lo=60, hi=180, window=12.0):
    """Beat-period estimate from onset-flux autocorrelation. conf < ~2 = no clear pulse (pads, drones).
    windows = per-window BPM (12 s) - spread shows tempo drift inside a take. Half/double-time is common."""
    f, hop = _flux(a)
    bpm, conf, alt = _acf_bpm(f, hop, lo, hi)
    w, ws = int(window / hop), []
    for s in range(0, max(1, len(f) - w + 1), w // 2):
        if len(f) >= w:
            ws.append(round(_acf_bpm(f[s:s + w], hop, lo, hi)[0], 1))
    return {'bpm': round(bpm, 1), 'conf': round(conf, 2), 'alt': alt, 'windows': ws}


def _goertzel(x, k_freq, sr):
    w = 2 * math.pi * k_freq / sr
    c = 2 * math.cos(w)
    s1 = s2 = 0.0
    for v in x:
        s1, s2 = v + c * s1 - s2, s1
    return s1 * s1 + s2 * s2 - c * s1 * s2


def chroma(a, blocks=40, block=0.25):
    """12 pitch-class energies (C..B, max = 1) from Goertzel bins C3..B6 on blocks spread over the clip."""
    m = _mono(a, 8000)
    n, d = int(block * m.sr), m.data
    starts = [int(i * (len(d) - n) / max(1, blocks - 1)) for i in range(blocks)] if len(d) > n else [0]
    win = [0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1)) for i in range(n)]
    pc = [0.0] * 12
    for s in starts:
        x = [d[s + i] * win[i] for i in range(min(n, len(d) - s))]
        tot = 1e-12
        bins = [0.0] * 12
        for midi in range(48, 96):
            p = _goertzel(x, 440 * 2 ** ((midi - 69) / 12), m.sr)
            bins[midi % 12] += p
            tot += p
        for i in range(12):
            pc[i] += bins[i] / tot
    top = max(pc) or 1
    return [round(v / top, 3) for v in pc]


def _corr(x, y):
    mx, my = sum(x) / 12, sum(y) / 12
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return num / den if den else 0.0


def key(a):
    """Key estimate (Krumhansl profiles on chroma). Relative major/minor confusions are common."""
    c = chroma(a)
    res = []
    for r in range(12):
        rot = c[r:] + c[:r]
        res.append((_corr(rot, MAJ), f'{NOTES[r]} major'))
        res.append((_corr(rot, MIN), f'{NOTES[r]} minor'))
    res.sort(reverse=True)
    return {'key': res[0][1], 'score': round(res[0][0], 2), 'alt': [k for _, k in res[1:3]], 'chroma': c}


def sync(a, b, max_lag=0.5):
    """Do two layers hit together? Onset-flux correlation at lag 0 vs the best lag within +-max_lag s.
    lag ~0 and corr0 close to best = phase-locked (safe to crossfade in the engine)."""
    fa, hop = _flux(a)
    fb, _ = _flux(b)
    n = min(len(fa), len(fb))
    fa, fb = fa[:n], fb[:n]
    na = math.sqrt(sum(x * x for x in fa)) or 1
    nb = math.sqrt(sum(x * x for x in fb)) or 1

    def c(L):
        return sum(fa[i] * fb[i + L] for i in range(max(0, -L), min(n, n - L))) / (na * nb)
    m = int(max_lag / hop)
    cs = {L: c(L) for L in range(-m, m + 1)}
    best = max(cs, key=cs.get)
    return {'corr0': round(cs[0], 3), 'best_lag_s': round(best * hop, 3), 'best_corr': round(cs[best], 3)}


def harmony(a, b):
    """Pitch-class (chroma) correlation of two clips: >= ~0.75 = same harmony (guide vs its orchestration,
    explore vs combat layer); unrelated keys land well below."""
    return round(_corr(chroma(a), chroma(b)), 2)


def check_loop(path, bpm, bars, beats=4, edge=4.0):
    """Music loop QA on a delivered file: bar-exact length, wrap seam, energy match across the wrap, tempo, key."""
    import qa
    r = qa.analyze(path, kind='loop')
    a = au.read(path)
    exp = loop_sec(bars, bpm, beats)
    e1 = au.loudness(au.crop(a, 0, edge))['lufs_i']
    e2 = au.loudness(au.crop(a, a.dur - edge))['lufs_i']
    t = tempo(a)
    issues = [x['msg'] for x in r['issues'] if x['sev'] in ('error', 'warn')]
    if abs(r['dur'] - exp) > 0.002:
        issues.append(f"length {r['dur']} s != {bars} bars at {bpm} BPM ({exp:.3f} s)")
    if e1 is not None and e2 is not None and abs(e1 - e2) > 2.0:
        issues.append(f'energy jump across the wrap: first {edge:g} s {e1} vs last {e2} LUFS')
    if not any(abs(x * m - bpm) / bpm < 0.015 for x in [t['bpm']] + t['alt'] for m in (1, 2, 0.5)):
        issues.append(f"tempo estimate {t['bpm']} (alt {t['alt']}) not near {bpm} - check by ear")
    return {'file': Path(path).name, 'dur': r['dur'], 'expected': round(exp, 3), 'lufs_i': r['lufs_i'],
            'tp': r['true_peak'], 'wrap_jump': r['wrap_jump'], 'edge_lufs': [e1, e2], 'bpm_est': t['bpm'],
            'key_est': key(a)['key'], 'issues': issues}


# ---------------------------------------------------------------- building
def fit_tempo(a, bpm_from, bpm_to):
    """Pitch-kept time stretch from the measured tempo to the grid tempo (keep |ratio-1| < ~6 %)."""
    if abs(bpm_from - bpm_to) < 0.05:
        return a
    return au.fx(a, [('stretch', bpm_from / bpm_to)])


def downbeat(a, bpm, search=(1.0, None)):
    """Strongest onset (s) within one bar after search[0] - a musical start point for crops."""
    f, hop = _flux(a)
    s = int(search[0] / hop)
    e = int((search[1] if search[1] else search[0] + bar_sec(bpm)) / hop)
    seg = f[s:e] or [0]
    return (s + seg.index(max(seg))) * hop


def bar_loop(a, bpm, bars, start=None, xfade_beats=4, beats=4):
    """Bar-exact seamless loop: crop `bars` + crossfade from `start` (default: downbeat after 1 s) and fold the
    extra into the head (equal power). Length = bars at bpm exactly (to the sample). The take must already be
    on tempo (fit_tempo) or the beats drift across the crossfade."""
    x = 60.0 / bpm * xfade_beats
    L = loop_sec(bars, bpm, beats)
    start = downbeat(a, bpm) if start is None else start
    if start + L + x > a.dur:
        raise ValueError(f'take too short: need {start + L + x:.1f} s from {start:.2f}, have {a.dur:.1f} s')
    seg = au.crop(a, start, start + L + x)
    n = int(round((L + x) * a.sr)) - int(round(L * a.sr))
    return au.make_loop(seg, n / a.sr)


def stitch(clips, xfade=2.0):
    """Equal-power crossfade concat. Cut points should sit on bar lines of the same tempo."""
    out = clips[0]
    for c in clips[1:]:
        n = int(xfade * out.sr)
        ch = out.ch
        head, tail = out.data[:(out.frames - n) * ch], out.data[(out.frames - n) * ch:]
        mixd = array('f', bytes(4 * n * ch))
        for f in range(n):
            t = f / n
            go, gi = math.cos(t * math.pi / 2), math.sin(t * math.pi / 2)
            for k in range(ch):
                mixd[f * ch + k] = tail[f * ch + k] * go + c.data[f * ch + k] * gi
        out = au.Audio(head + mixd + c.data[n * ch:], out.sr, ch)
    return out


def extend(src, out, total, prompt, model='medium', seed=None, keep=None, context=None, **kw):
    """Continue `src` to `total` seconds with sa3 continuation (regenerate from `keep` s to `total`).
    keep defaults to dur - 4 s: generated takes fade out over their last 1-3 s, and continuing after the fade
    leaves a dip/gap at the seam. With `context` (s), only `context` seconds before `keep` condition the new part
    (keeps the canvas small) and the result is spliced back onto the source. Returns the output path."""
    import sa3
    src, out = Path(src), Path(out)
    full = au.read(src, sr=44100)
    keep = full.dur - 4.0 if keep is None else keep
    if not context or keep <= context:
        sa3.generate(prompt, out, model=model, seed=seed, init=src, inpaint=(keep, total), **kw)
        return str(out)
    cpath = out.with_name(out.stem + '_ctx.wav')
    au.write(au.crop(full, keep - context, keep), cpath, bits=16)
    gpath = out.with_name(out.stem + '_cont.wav')
    sa3.generate(prompt, gpath, model=model, seed=seed, init=cpath, inpaint=(context, context + total - keep), **kw)
    new = au.read(gpath, sr=44100)
    au.write(au.Audio(au.crop(full, 0, keep - context).data + new.data, 44100, 2), out, bits=16)
    for p in (cpath, gpath):
        p.unlink()
    return str(out)


def layer(src, out, prompt, strength=0.6, model='medium', seed=None, **kw):
    """A sibling layer (combat over explore, or the reverse) by audio-to-audio from `src`: same length, and in
    tests mostly the same tempo/key/phrase positions, so the engine can crossfade them. strength = init_noise
    (0.45 close sibling .. 0.75 new arrangement)."""
    import sa3
    d = au.probe(src)['dur']
    return sa3.generate(prompt, out, model=model, seed=seed, duration=d, init=src, init_noise=strength,
                        padding=kw.pop('padding', 6), **kw)['path']


def guide(melody, bpm, chords=None, pulse=True, bars=None):
    """Render a plain synth sketch (melody + chord pad + 8th-note pulse) as an audio-to-audio source: text prompts
    cannot write a melody, so a motif is carried into a cue by `sa3.generate(init=guide, init_noise=0.6-0.8)`.
    melody: [(midi or None, beats)], chords: [([midi..], beats)] -> stereo Audio, looped/cut to `bars` if given."""
    import synth as sy
    b = 60.0 / bpm
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    layers, t = [], 0.0
    for m, beats in melody:
        if m is not None:
            d = beats * b
            n = sy.envelope(sy.tone(hz(m), d, 'saw', 0.5), 0.02, 0.2, 0.7, 0.08)
            layers.append((sy.lowpass(n, 2500), t, -6))
        t += beats * b
    total = bars * 4 * b if bars else t
    t = 0.0
    for notes, beats in (chords or []):
        d = beats * b
        for m in notes:
            layers.append((sy.envelope(sy.tone(hz(m), d, 'tri', 0.3), 0.3, 0.1, 0.9, 0.3), t, -12))
        t += d
    if pulse and chords:
        t, k = 0.0, 0
        for notes, beats in chords:
            for i in range(int(beats * 2)):
                layers.append((sy.decay(sy.tone(hz(notes[0] - 12), b / 2, 'square', 0.3), b / 2), t + i * b / 2, -14))
            t += beats * b
    return au.mix([(au.conform(x, ch=2), off, g) for x, off, g in layers], length=total)


def seam_png(path, out, window=8.0):
    """Loop seam view: last `window` s + first `window` s (seam at the centre) as waveform + spectrogram."""
    import qa
    a = au.read(path)
    w = min(window, a.dur / 2)
    tmp = Path(out).with_suffix('.seam.wav')
    au.write(au.concat([au.crop(a, a.dur - w), au.crop(a, 0, w)]), tmp)
    qa.review_png(tmp, out, 1000, f'{Path(path).name} - seam at centre')
    tmp.unlink()
    return str(out)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        a = au.read(p)
        t, k = tempo(a), key(a)
        print(f"{Path(p).name}: {a.dur:.1f}s  tempo {t['bpm']} (conf {t['conf']}, alt {t['alt']}, windows {t['windows']})"
              f"  key {k['key']} ({k['score']}, alt {k['alt']})")
