"""Scalar coverage fields in centered texture space. All frames use one seed."""
import numpy as np

MASKS = ("soft", "ring", "star", "streak", "slash", "smoke", "splat", "noise", "cells")
SHOTS = ("shockwave", "burst", "slash", "smoke", "lightning")
LOOPS = ("flame", "portal")
TILES = ("noise", "cells", "flow")
TAU = 2 * np.pi


def sat(v):
    return np.clip(v, 0, 1)


def ease(v):
    v = sat(v)
    return v * v * (3 - 2 * v)


def bell(v):
    return np.exp(-v * v)


def coords(size):
    # Sample pixel centers. Positive y points down, angles advance clockwise.
    axis = (np.arange(size, dtype=np.float32) + 0.5) * (2 / size) - 1
    return axis[None, :], axis[:, None]


def noise(u, v, scale, seed):
    """Periodic value noise with a period of one on either axis."""
    lut = np.random.default_rng(seed).random((scale, scale), dtype=np.float32)
    px = np.asarray((u % 1) * scale, dtype=np.float32)
    py = np.asarray((v % 1) * scale, dtype=np.float32)
    x, y = px.astype(np.int32), py.astype(np.int32)
    dx, dy = ease(px - x.astype(np.float32)), ease(py - y.astype(np.float32))
    x1, y1 = (x + 1) % scale, (y + 1) % scale
    x, y = x % scale, y % scale
    a = lut[y, x] * (1 - dx) + lut[y, x1] * dx
    b = lut[y1, x] * (1 - dx) + lut[y1, x1] * dx
    return a * (1 - dy) + b * dy


def fbm(u, v, seed, scale=4, octaves=5):
    value, weight, total = 0, 1, 0
    for i in range(octaves):
        value = value + weight * noise(u, v, scale << i, seed + 73 * i)
        total += weight
        weight *= 0.55
    return (value / total - 0.5) * 2


def tile(kind, u, v, seed):
    a = fbm(u, v, seed)
    b = fbm(u, v, seed + 991)
    if kind == "flow":
        # Unsigned RG displacement with neutral at midgray.
        return np.stack([sat(0.5 + a), sat(0.5 + b), np.zeros_like(a)], axis=-1)
    u, v = u + a * 0.062, v + b * 0.062
    if kind == "noise":
        return sat(0.5 + fbm(u, v, seed + 9) * 0.96)
    # Cellular edges from the two closest sites on a wrapping grid.
    n = 6
    sites = np.random.default_rng(seed).uniform(0.14, 0.86, (n, n, 2)).astype(np.float32)
    x, y = u * n, v * n
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    near = second = 10
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            offset = sites[(j + dy) % n, (i + dx) % n]
            d = np.hypot(x - (i + dx) - offset[..., 0], y - (j + dy) - offset[..., 1])
            second = np.minimum(second, np.maximum(d, near))
            near = np.minimum(near, d)
    return bell((second - near) * 14) * 0.73 + bell((second - near) * 3) * 0.27


def spokes(r, angle, seed, count, reach, width, hollow=0.0):
    """Tapering, uneven rays. Per-sector random values remain stable in time."""
    sector = angle * (count / TAU)
    idx = np.floor(sector).astype(int)
    jitter, length, size = np.random.default_rng(seed).random((3, count), dtype=np.float32)
    offset = (sector - idx.astype(np.float32) - 0.18 - jitter[idx] * 0.64) * TAU / count
    distance = r / (reach * (0.36 + 0.64 * length[idx]))
    taper = sat(1 - distance)
    ray = sat(1 - np.abs(offset) * r / (width * (0.04 + size[idx] * taper) + 0.001))
    return ray * ease(taper * 7) * ease((distance - hollow) * 10) * (0.6 + size[idx] * 0.6)


def field(kind, x, y, t, seed):
    if kind in TILES:
        return tile(kind, (x + 1) * 0.5, (y + 1) * 0.5, seed)
    r = np.hypot(x, y)
    angle = np.arctan2(y, x)
    if kind == "soft":
        return bell(r * 2.35)
    if kind == "ring":
        return bell((r - 0.67) * 25)
    if kind == "star":
        cross = bell(x / (0.009 + 0.042 * bell(y * 8))) * bell(y * 2.5)
        cross += bell(y / (0.009 + 0.042 * bell(x * 8))) * bell(x * 1.9)
        return cross + 0.45 * bell(r * 5) + 0.6 * spokes(r, angle, seed, 12, 0.56, 0.035)
    if kind == "streak":
        return bell((x + 0.12) * 1.7) * (bell(y * 38) + 0.34 * bell(y * 10)) * ease((0.83 - x) * 2)
    if kind == "splat":
        edge = fbm(x * 0.8, y * 0.8, seed)
        blob = 0.39 + 0.26 * edge - r
        rng = np.random.default_rng(seed)
        for _ in range(22):
            a, d, width = rng.uniform(0, TAU), rng.uniform(0.39, 0.82), rng.uniform(0.016, 0.093)
            along = x * np.cos(a) + y * np.sin(a)
            side = y * np.cos(a) - x * np.sin(a)
            drop = width - np.hypot((along - d) * 0.83, side)
            if d < 0.64:
                drop = np.maximum(drop, width * 0.84 - np.hypot((along - d * 0.54) * 0.22, side))
            blob = np.maximum(blob, drop + 0.036 * edge)
        return ease(0.5 + blob * 66)
    if kind == "slash":
        # The tip advances first. At the end the tail catches up.
        tip = -2.01 + 4.71 * ease(t * 1.5)
        catch = sat((t - 0.27) / 0.73)
        tail = -2.7 + 5.4 * (0.5 * ease(catch) + 0.5 * catch)
        u = sat((angle - tail) / max(tip - tail, 0.001))
        shape = np.sin(np.pi * u) * ease(8 * u) * ease(12 * (1 - u))
        shape *= ease((tip - tail) * 0.78)
        d = r - (0.56 + 0.098 * angle + 0.037 * np.cos(2 * angle))
        blade = bell(d / (0.006 + 0.069 * shape))
        ribbons = bell((d + 0.126 * shape) * 90) + bell((d - 0.11 * shape) * 120)
        glow = bell(d / (0.016 + 0.134 * np.sqrt(sat(shape))))
        return (1.22 * blade + 0.4 * ribbons + 0.32 * glow) * ease(shape * 3) * ease((1 - t) * 4.4)
    if kind == "burst":
        phase = 1 - (1 - t) ** 3.7
        rays = spokes(r, angle, seed, 27, 0.19 + phase * 0.78, 0.065 * (1 - t), t * 0.94)
        fine = spokes(r, angle, seed + 3, 49, 0.34 + phase * 0.6, 0.02, t)
        core = bell(r / (0.07 + 0.25 * phase)) * 1.7 * (1 - t) ** 4
        return (rays + 0.65 * fine) * ease((1 - t) * 2) + core
    if kind == "shockwave":
        radius = 0.075 + 0.75 * (1 - (1 - t) ** 2.6)
        n = fbm(x * 0.6, y * 0.6 + 0.1 * t, seed)
        d = r - radius + (0.025 + t * 0.13) * n
        rim = bell(d / (0.019 + t * 0.036)) * 1.1
        wake = bell((d + 0.086) * 9) * sat(0.54 + 1.4 * n) * 0.84
        echo = bell((d + 0.06 + t * 0.26 + 0.066 * n) * 49) * 0.47
        chips = spokes(r, angle, seed + 5, 67, radius * 1.12, 0.032, 0.67)
        return (rim + wake + echo + 0.56 * chips) * ease((1 - t) * 1.42) + bell(r * 4) * (1 - t) ** 8
    if kind == "smoke":
        # Drift and expand the domain so fine wisps travel with the plume.
        scale = 0.38 + 0.58 * np.sqrt(t)
        u, v = x / scale, (y + 0.35 * t - 0.16) / scale
        a = fbm(u * 0.39, v * 0.39 + t * 0.23, seed)
        b = fbm(u * 0.54 + a * 0.33, v * 0.54 + 0.17 * a, seed + 5)
        density = 0.66 - np.hypot(u, v) + 0.69 * b + 0.43 * a
        return ease(1.32 * density + 0.14) * (0.72 + 0.38 * a) * ease((1 - t) * 1.6)
    if kind == "lightning":
        n = fbm(x * 0.62, 0.13 + t * 0.42, seed, 6, 6)
        center = n * 0.55 * (1 - x * x)
        width = 0.009 + 0.014 * (1 - t)
        dist = y - center
        main = bell(dist / width) + 0.42 * bell(dist * 15) + 0.17 * bell(dist * 5)
        for i, root in enumerate((-0.57, -0.32, 0.1, 0.36)):
            f = sat((x - root) * 2.6)
            branch = dist + (-1) ** i * f * (0.27 + 0.37 * fbm(x, t * 0.33, seed + i + 3))
            main += 0.78 * bell(branch / (width * 0.63)) * (1 - f) * (x > root)
        return main * ease((1 - t) * 1.8) * (1 - 0.25 * np.sin(t * 15) ** 2) * ease((0.97 - abs(x)) * 5)
    if kind == "flame":
        # Advect exactly one period upwards during the loop.
        h = sat((0.8 - y) / 1.68)
        n = fbm(x * 0.5, y * 0.36 + t, seed, 4, 5)
        v = fbm(x * 0.65 + n * 0.21, y * 0.4 + t, seed + 1, 5, 4)
        plume = abs(x + 0.36 * h * n + 0.09 * np.sin(TAU * t + y * 5)) / (0.12 + 0.47 * (1 - h))
        heat = 0.99 - 0.73 * h - 0.63 * plume + (0.22 + 0.72 * h) * v + 0.24 * n
        return ease(heat * 1.26) * ease((0.87 - y) * 5 - x * x * 5)
    if kind == "portal":
        # Polar noise wraps at the atan seam. The spiral travels inward.
        u = angle / TAU + 0.73 * r - t
        n = fbm(u, r * 1.4, seed, 5)
        d = r - 0.60 + n * 0.115 + 0.027 * np.sin(TAU * 3 * u)
        strand = bell(d * 28) + 0.55 * bell((d + 0.095 + 0.08 * n) * 53)
        aura = (0.4 + n * 0.39) * bell(d * 5.4)
        return (strand + aura + bell((d - 0.12) * 43) * sat(n + 0.24)) * ease((r - 0.13) * 3)
    raise ValueError(f"Unknown recipe {kind}")


def render(kind, size, seed, t, power):
    x, y = coords(size)
    # Keep temporary noise grids bounded for high-resolution art. All bands use
    # the same coordinate system and seed, so features continue across rows.
    shape = (size, size, 3) if kind == "flow" else (size, size)
    output = np.empty(shape, dtype=np.float32)
    rows = max(1, 1024 ** 2 // size)
    for start in range(0, size, rows):
        band = y[start:start + rows]
        data = field(kind, x, band, t, seed)
        if kind not in TILES:
            data *= ease((1 - 1 / size - np.maximum(abs(x), abs(band))) * 12)
        output[start:start + rows] = data if kind == "flow" else sat(data) ** power
    return output
