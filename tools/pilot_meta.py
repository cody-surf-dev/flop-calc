#!/usr/bin/env python3
"""Pilot: size of a full flop+turn library entry. Counts action nodes and combo×action cells per street; bytes if stored as uint8 freq + int16 EV."""
import json, sys
d = json.load(open(sys.argv[1])); secs = int(sys.argv[3]); raw = int(sys.argv[4])
st = {0: [0, 0], 1: [0, 0], 2: [0, 0]}
def walk(n, street):
    if not isinstance(n, dict): return
    if n.get("node_type") == "action_node" and "strategy" in n:
        s = n["strategy"]["strategy"]; a = len(n["strategy"]["actions"])
        st[street][0] += 1; st[street][1] += len(s) * a
        for c in n.get("childrens", {}).values(): walk(c, street)
    elif n.get("node_type") == "chance_node":
        for c in n.get("dealcards", {}).values(): walk(c, street + 1)
walk(d, 0)
cells = sum(v[1] for v in st.values())
json.dump({"sec": secs, "raw_mb": round(raw / 1e6, 1), "nodes": {k: v[0] for k, v in st.items()}, "cells": {k: v[1] for k, v in st.items()},
           "packed_mb": round(cells * 3 / 1e6, 2)}, open(sys.argv[2], "w"))
