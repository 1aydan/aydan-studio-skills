"""Design maths checks (Python 3 stdlib only) - prints markdown tables, optional CSV.

    python tuning.py curve --kind exp --start 100 --growth 1.15 --levels 20
    python tuning.py curve --kind poly --start 50 --power 2 --levels 30 --round 10
    python tuning.py curve --kind scurve --start 10 --end 500 --levels 40 --steep 8
    python tuning.py combat tuning.json        # weapons x enemies: DPS, hits-to-kill, time-to-kill
    python tuning.py economy tuning.json       # income vs purchases: session each unlock is affordable

tuning.json (see templates/new_design/tuning.json):
  "armor_formula": "percent" (dmg*100/(100+armor)) | "flat" (max(1, dmg-armor))
  "weapons":  {name: {damage, rate (hits/s), crit_chance 0-1, crit_mult, accuracy 0-1, type (default "kinetic")}}
  "enemies":  {name: {hp, armor, resist: {type: multiplier} (optional), ttk: [min_s, max_s] (optional target)}}
  "economy":  {income_per_session: n | [n, ...], start: n, purchases: [{name, cost, target_session}]}
"""
import argparse, csv, json, math, sys


def table(headers, rows, csv_path=None):
    print('| ' + ' | '.join(headers) + ' |')
    print('|' + '---|' * len(headers))
    for r in rows:
        print('| ' + ' | '.join(str(c) for c in r) + ' |')
    if csv_path:
        with open(csv_path, 'w', newline='') as f:
            csv.writer(f).writerows([headers] + rows)


def fmt(x):
    return f'{x:,.0f}' if abs(x) >= 100 else f'{x:,.2f}'.rstrip('0').rstrip('.')


# ---------------------------------------------------------------- curve
def curve_value(a, level):
    n = level - 1                                    # level 1 = start
    if a.kind == 'linear':
        return a.start + a.step * n
    if a.kind == 'poly':
        return a.start * level ** a.power
    if a.kind == 'exp':
        return a.start * a.growth ** n
    t = n / max(1, a.levels - 1)                     # scurve: logistic from start to end, normalised to hit both
    f = lambda x: 1 / (1 + math.exp(-a.steep * (x - a.mid)))
    return a.start + (a.end - a.start) * (f(t) - f(0)) / (f(1) - f(0))


def curve(a):
    rows, total, prev = [], 0, None
    for lv in range(1, a.levels + 1):
        v = curve_value(a, lv)
        if a.round:
            v = max(a.round, round(v / a.round) * a.round)
        total += v
        delta = '' if prev is None else f'{fmt(v - prev)} ({(v / prev - 1) * 100:+.0f}%)' if prev else fmt(v - prev)
        rows.append([lv, fmt(v), delta, fmt(total)])
        prev = v
    table(['Level', 'Value', 'Delta', 'Cumulative'], rows, a.csv)


# ---------------------------------------------------------------- combat
def combat(a):
    d = json.load(open(a.file, encoding='utf-8'))
    flat = d.get('armor_formula', 'percent') == 'flat'
    rows = []
    for en, e in d['enemies'].items():
        for wn, w in d['weapons'].items():
            dmg = max(1, w['damage'] - e.get('armor', 0)) if flat else w['damage'] * 100 / (100 + e.get('armor', 0))
            dmg *= e.get('resist', {}).get(w.get('type', 'kinetic'), 1)   # e.g. shield: {"kinetic": 0.5}
            crit = 1 + w.get('crit_chance', 0) * (w.get('crit_mult', 1) - 1)
            acc = w.get('accuracy', 1)
            hits = math.ceil(e['hp'] / (dmg * crit))         # expected, crits averaged in
            worst = math.ceil(e['hp'] / dmg)                 # no crits
            ttk = (math.ceil(hits / acc) - 1) / w['rate']    # first hit lands at t=0
            lo, hi = e.get('ttk', [None, None])
            flag = 'fast' if lo is not None and ttk < lo else 'slow' if hi is not None and ttk > hi else ''
            rows.append([en, wn, fmt(dmg * crit * w['rate'] * acc), hits, worst, fmt(ttk), flag])
    table(['Enemy', 'Weapon', 'DPS', 'Hits (avg)', 'Hits (no crit)', 'TTK s', 'Target'], rows, a.csv)


# ---------------------------------------------------------------- economy
def economy(a):
    e = json.load(open(a.file, encoding='utf-8'))['economy']
    inc = e['income_per_session']
    inc = inc if isinstance(inc, list) else [inc]
    wallet, todo, rows, s = e.get('start', 0), list(e['purchases']), [], 0
    while todo and s < a.sessions:
        s += 1
        wallet += inc[min(s - 1, len(inc) - 1)]
        while todo and wallet >= todo[0]['cost']:
            p = todo.pop(0)
            wallet -= p['cost']
            tgt = p.get('target_session')
            flag = '' if tgt is None else 'early' if s < tgt else 'late' if s > tgt else 'on target'
            rows.append([p['name'], fmt(p['cost']), s, tgt if tgt is not None else '', flag, fmt(wallet)])
    rows += [[p['name'], fmt(p['cost']), f'> {a.sessions}', p.get('target_session', ''), 'late', ''] for p in todo]
    table(['Purchase', 'Cost', 'Session bought', 'Target', 'Flag', 'Left after'], rows, a.csv)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('curve', help='progression table')
    c.add_argument('--kind', choices=['linear', 'poly', 'exp', 'scurve'], required=True)
    c.add_argument('--start', type=float, required=True, help='value at level 1')
    c.add_argument('--levels', type=int, default=20)
    c.add_argument('--step', type=float, default=10, help='linear: added per level')
    c.add_argument('--power', type=float, default=2, help='poly: start * level^power')
    c.add_argument('--growth', type=float, default=1.1, help='exp: multiplier per level')
    c.add_argument('--end', type=float, help='scurve: value at the last level')
    c.add_argument('--mid', type=float, default=0.5, help='scurve: steepest point (0-1 of the range)')
    c.add_argument('--steep', type=float, default=8, help='scurve: steepness')
    c.add_argument('--round', type=float, help='round values to this step')
    for n in ('combat', 'economy'):
        s = sub.add_parser(n)
        s.add_argument('file', help='tuning.json')
        if n == 'economy':
            s.add_argument('--sessions', type=int, default=100)
    for s in sub.choices.values():
        s.add_argument('--csv', help='also write the table to this CSV')
    a = p.parse_args()
    if a.cmd == 'curve' and a.kind == 'scurve' and a.end is None:
        p.error('scurve needs --end')
    {'curve': curve, 'combat': combat, 'economy': economy}[a.cmd](a)


if __name__ == '__main__':
    main()
