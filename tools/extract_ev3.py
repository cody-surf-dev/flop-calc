#!/usr/bin/env python3
"""Compact turn tables from a TexasSolver dump with set_dump_rounds 2.
Lines from the flop root: xx (check-check), xbc (check, small bet, call), bc (small bet, call).
For ~8 representative turn cards: r = OOP first, x = IP after check, b = OOP vs smallest IP bet.
Output: {"t": {line: {card: {"a": {...}, "r": {hand: [%]}, ...}}}, "l": {card: label}}"""
import json, re, sys
R = "AKQJT98765432"
def cls(c):
    a, b = c[:2], c[2:]
    i, j = R.index(a[0]), R.index(b[0])
    if i > j: a, b, i, j = b, a, j, i
    if i == j: return a[0] * 2
    return a[0] + b[0] + ("s" if a[1] == b[1] else "o")
SC = 10
LOSS = {}
def agg(node):
    """strategy % per hand class; LOSS[id(node)] = EV loss of each action vs the best one, 0.01 bb (from per-combo evs)"""
    if not node or node.get("node_type") != "action_node": return None, None
    st = node["strategy"]; acts = st["actions"]; acc = {}; ev = node.get("evs") or {}; ea = {}
    for combo, f in st["strategy"].items():
        k = cls(combo); s = acc.setdefault(k, [0.0] * len(acts) + [0])
        for t, v in enumerate(f): s[t] += v
        s[-1] += 1
        e = ev.get(combo)
        if e and len(e) == len(acts) and all(isinstance(x, (int, float)) and x == x for x in e):
            q = ea.setdefault(k, [0.0] * len(acts) + [0])
            for t, v in enumerate(e): q[t] += v
            q[-1] += 1
    los = {}
    for k, q in ea.items():
        m = [x / q[-1] for x in q[:-1]]; b = max(m)
        los[k] = [round((b - x) / SC * 100) for x in m]
    LOSS[id(node)] = los
    return [a.replace(".000000", "") for a in acts], {k: [round(100 * x / v[-1]) for x in v[:-1]] for k, v in acc.items()}
def ch(n, a): return (n or {}).get("childrens", {}).get(a)
HALF = [None]
def half(n):
    """ставка ближе всего к 50% банка (линии на тёрн), иначе самая маленькая"""
    ks = [k for k in (n or {}).get("childrens", {}) if k.startswith("BET")]
    if not ks: return None
    if HALF[0] is None: return min(ks, key=lambda k: float(k.split()[1]))
    return min(ks, key=lambda k: abs(float(k.split()[1]) - HALF[0]))
def small(n, kind="BET"):
    ks = [k for k in (n or {}).get("childrens", {}) if k.startswith(kind)]
    return min(ks, key=lambda k: float(k.split()[1])) if ks else None
def nodes3(t):
    out = {"a": {}, "e": {}}
    def put(key, node):
        a, m = agg(node); out["a"][key], out[key] = a, m
        if LOSS.get(id(node)): out["e"][key] = LOSS[id(node)]
    put("r", t)
    c = ch(t, "CHECK"); put("x", c)
    sb = small(c)
    if sb: put("b", ch(c, sb)); out["a"]["bs"] = sb
    B = {}
    for k in (c or {}).get("childrens", {}):
        if not k.startswith("BET"): continue
        n = ch(c, k); a, m = agg(n)
        if not m: continue
        B[k.replace(".000000", "")] = {"a": a, "s": m, "e": LOSS.get(id(n), {})}
    if B: out["B"] = B
    if not out["e"]: del out["e"]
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
    x = ch(d, "CHECK"); sb = half(x)
    if sb: lines["xbc"] = ch(ch(x, sb), "CALL")
    sb2 = half(d)
    if sb2: lines["bc"] = ch(ch(d, sb2), "CALL")
    out = {"t": {}, "l": {}, "f": nodes3(d)}
    for ln, cn in lines.items():
        if not cn or cn.get("node_type") != "chance_node": continue
        dc = {c: v for c, v in cn.get("dealcards", {}).items() if c not in board and isinstance(v, dict) and "strategy" in v}
        lab = pick(list(dc), board)
        out["l"].update(lab)
        out["t"][ln] = {c: nodes3(dc[c]) for c in lab}
    json.dump(out, open(dst, "w"), separators=(",", ":"))
def expand(rs, board):
    """range string → {combo: weight}, board cards removed"""
    out = {}; S = "shdc"
    for part in rs.split(","):
        part = part.strip()
        if not part: continue
        h, w = (part.split(":") + ["1"])[:2]; w = float(w)
        a, b = h[0], h[1]; kind = h[2:] if len(h) > 2 else ""
        for x in S:
            for y in S:
                if a == b and S.index(y) <= S.index(x): continue
                if kind == "s" and x != y: continue
                if kind == "o" and x == y: continue
                c1, c2 = a + x, b + y
                if c1 in board or c2 in board: continue
                out[c1 + c2] = w
    return out
def cval(node, combo):
    """strategy-weighted EV of the node player's combo (solver units)"""
    st = node["strategy"]["strategy"]; ev = node.get("evs") or {}
    for c in (combo, combo[2:] + combo[:2]):
        if c in st and c in ev:
            if not all(isinstance(e, (int, float)) for e in ev[c]): return None
            return sum(p * e for p, e in zip(st[c], ev[c]))
    return None
def roots(d, job, board):
    """u = value of the flop for each player per class, 0.01 bb: EV(solver) + pot/2 = expected chips from here vs the stack at the flop"""
    txt = open(job).read(); pot = float(re.search(r"set_pot ([\d.]+)", txt).group(1))
    ro = expand(re.search(r"set_range_oop (\S+)", txt).group(1), board); ri = expand(re.search(r"set_range_ip (\S+)", txt).group(1), board)
    acts = d["strategy"]["actions"]; st = d["strategy"]["strategy"]
    fr = [0.0] * len(acts); W = 0
    for c, w in ro.items():
        s = st.get(c) or st.get(c[2:] + c[:2])
        if not s: continue
        for k, p in enumerate(s): fr[k] += w * p
        W += w
    fr = [x / W for x in fr] if W else fr
    def agg2(rng, f):
        acc = {}
        for c, w in rng.items():
            v = f(c)
            if v is None or v != v: continue
            k = cls(c); a = acc.setdefault(k, [0.0, 0.0]); a[0] += w * v; a[1] += w
        return {k: round((a[0] / a[1] + pot / 2) / SC * 100) for k, a in acc.items() if a[1] > 0}
    kids = [ch(d, a.replace(".000000", "")) or d["childrens"].get(a) for a in acts]
    def ipv(c):
        t = 0
        for f, kid in zip(fr, kids):
            if f < 1e-6: continue
            if not kid or kid.get("node_type") != "action_node": return None
            v = cval(kid, c)
            if v is None: return None
            t += f * v
        return t
    return {"o": agg2(ro, lambda c: cval(d, c)), "i": agg2(ri, ipv), "fr": [round(x * 1000) for x in fr]}
if __name__ == "__main__":
    if len(sys.argv) > 4: HALF[0] = float(re.search(r"set_pot ([\d.]+)", open(sys.argv[4]).read()).group(1)) / 2
    main(*sys.argv[1:4])
    if len(sys.argv) > 4:
        d = json.load(open(sys.argv[1])); o = json.load(open(sys.argv[3]))
        o["u"] = roots(d, sys.argv[4], sys.argv[2].split(",")); json.dump(o, open(sys.argv[3], "w"), separators=(",", ":"))
