#!/usr/bin/env python3
"""Compact turn tables from a TexasSolver dump with set_dump_rounds 2.
Lines from the flop root: xx (check-check), xbc (check, small bet, call), bc (small bet, call).
For ~8 representative turn cards: r = OOP first, x = IP after check, b = OOP vs smallest IP bet.
Output: {"t": {line: {card: {"a": {...}, "r": {hand: [%]}, ...}}}, "l": {card: label}}"""
import json, sys
R = "AKQJT98765432"
def cls(c):
    a, b = c[:2], c[2:]
    i, j = R.index(a[0]), R.index(b[0])
    if i > j: a, b, i, j = b, a, j, i
    if i == j: return a[0] * 2
    return a[0] + b[0] + ("s" if a[1] == b[1] else "o")
def agg(node):
    if not node or node.get("node_type") != "action_node": return None, None
    st = node["strategy"]; acts = st["actions"]; acc = {}
    for combo, f in st["strategy"].items():
        k = cls(combo); s = acc.setdefault(k, [0.0] * len(acts) + [0])
        for t, v in enumerate(f): s[t] += v
        s[-1] += 1
    return [a.replace(".000000", "") for a in acts], {k: [round(100 * x / v[-1]) for x in v[:-1]] for k, v in acc.items()}
def ch(n, a): return (n or {}).get("childrens", {}).get(a)
def small(n, kind="BET"):
    ks = [k for k in (n or {}).get("childrens", {}) if k.startswith(kind)]
    return min(ks, key=lambda k: float(k.split()[1])) if ks else None
def nodes3(t):
    out = {"a": {}}
    a, m = agg(t); out["a"]["r"], out["r"] = a, m
    c = ch(t, "CHECK"); a, m = agg(c); out["a"]["x"], out["x"] = a, m
    sb = small(c)
    if sb: a, m = agg(ch(c, sb)); out["a"]["b"], out["b"] = a, m; out["a"]["bs"] = sb
    return out
def pick(cards, board):
    """~8 typical turns among the cards the solver kept"""
    br = [c[0] for c in board]; bs = [c[1] for c in board]; hi = min(R.index(r) for r in br); lo = max(R.index(r) for r in br)
    suitcnt = {s: bs.count(s) for s in set(bs)}
    lab = {}
    def add(c, l):
        if c and c not in lab and len(lab) < 8: lab[c] = l
    def first(f):
        for c in sorted(cards, key=lambda c: R.index(c[0])):
            if c not in lab and f(c): return c
    fl = [s for s, n in suitcnt.items() if n >= 2]
    add(first(lambda c: R.index(c[0]) < hi and c[0] in "AK" and c[1] not in fl), "оверкарта")
    add(first(lambda c: c[0] == R[hi] and c[1] not in fl), "пара верхней")
    add(first(lambda c: c[0] == R[lo] and c[1] not in fl), "пара нижней")
    if fl: add(first(lambda c: c[1] == fl[0] and c[0] not in br), "флеш-карта")
    else: add(first(lambda c: c[1] in bs and c[0] not in br and R.index(c[0]) > hi), "вторая масть")
    add(first(lambda c: R.index(c[0]) > lo and c[0] not in br and c[1] not in fl), "бланк ниже")
    add(first(lambda c: hi < R.index(c[0]) < lo and c[0] not in br and c[1] not in fl), "карта внутри")
    add(first(lambda c: R.index(c[0]) < hi and c[0] not in br and c[0] not in "AK" and c[1] not in fl), "оверкарта (средняя)")
    rest = sorted((c for c in cards if c not in lab), key=lambda c: R.index(c[0]))
    for c in rest[::max(1, len(rest) // 3)]: add(c, "другая")
    return lab
def main(src, board, dst):
    d = json.load(open(src)); board = board.split(",")
    lines = {"xx": ch(ch(d, "CHECK"), "CHECK")}
    x = ch(d, "CHECK"); sb = small(x)
    if sb: lines["xbc"] = ch(ch(x, sb), "CALL")
    sb2 = small(d)
    if sb2: lines["bc"] = ch(ch(d, sb2), "CALL")
    out = {"t": {}, "l": {}, "f": nodes3(d)}
    for ln, cn in lines.items():
        if not cn or cn.get("node_type") != "chance_node": continue
        dc = {c: v for c, v in cn.get("dealcards", {}).items() if c not in board and isinstance(v, dict) and "strategy" in v}
        lab = pick(list(dc), board)
        out["l"].update(lab)
        out["t"][ln] = {c: nodes3(dc[c]) for c in lab}
    json.dump(out, open(dst, "w"), separators=(",", ":"))
if __name__ == "__main__":
    main(*sys.argv[1:4])
