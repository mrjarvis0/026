"""PLAN.md "Tuning": a small grid on the OLD coins, 2023-2024 only.

    python tune.py w
    python tune.py d
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import lab
import boom

OUT = lab.HERE / "data"
W_SETS = {"base": ("base",), "base+har": ("base", "har"), "base+har+flow": ("base", "har", "flow")}
D_SETS = {"positioning": ("positioning",), "base+positioning": ("base", "positioning"),
          "base+har+positioning": ("base", "har", "positioning"), "base+flow+positioning": ("base", "flow", "positioning"),
          "base+har+flow+positioning": ("base", "har", "flow", "positioning")}


def w_maker(depth: int, leaf: int, lr: float, iters: int):
    def make():
        m = boom._model("trees")
        m.set_params(max_depth=depth, min_samples_leaf=leaf, learning_rate=lr, max_iter=iters)
        return m
    return make


def d_maker(c: float):
    def make():
        m = lab.detector._filled_logistic(None)
        m[-1].set_params(C=c)
        return m
    return make


def tune_w() -> None:
    d = lab.load()
    y = d["_sy4"].to_numpy(float)
    for name, groups in W_SETS.items():
        for depth in (2, 3, 4):
            for leaf in (500, 2000):
                for lr, iters in ((0.05, 200), (0.02, 500)):
                    aps, precisions = [], []
                    for yr in lab.YEARS:
                        start, end = lab.year(yr)
                        score, cut = lab.scores(d, y, lab.columns(groups), w_maker(depth, leaf, lr, iters), start, end, 4)
                        r = lab.judge(d, y, score, cut, ((d._time >= start) & (d._time < end)).to_numpy(), 4)
                        aps.append(r["ap"]), precisions.append(r["precision"])
                    row = {"set": name, "depth": depth, "leaf": leaf, "lr": lr, "iters": iters,
                           "ap": float(np.mean(aps)), "aps": aps, "precisions": precisions}
                    with open(OUT / "tune_w.jsonl", "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row) + "\n")
                    print(name, depth, leaf, lr, iters, f"AP {aps[0]:.4f}/{aps[1]:.4f} top3% {precisions[0]:.1%}/{precisions[1]:.1%}", flush=True)


def tune_d() -> None:
    d = lab.load()
    way = d["_way4"].to_numpy(float)
    for name, groups in D_SETS.items():
        for c in (0.003, 0.01, 0.1, 1.0):
            hits, years = [], []
            for yr in lab.YEARS:
                train, mine = lab.masks(d._time, *lab.year(yr), 4)
                train, mine = train & (way != 0), mine & (way != 0)
                model = d_maker(c)().fit(d.loc[train, lab.columns(groups)], way[train] == 1)
                hit = model.predict(d.loc[mine, lab.columns(groups)]) == (way[mine] == 1)
                hits.append(hit), years.append(float(hit.mean()))
            row = {"set": name, "C": c, "accuracy": float(np.concatenate(hits).mean()), "years": years}
            with open(OUT / "tune_d.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            print(name, c, f"pooled {row['accuracy']:.2%} years {years[0]:.1%}/{years[1]:.1%}", flush=True)


def best(task: str) -> dict:
    rows = [json.loads(l) for l in (OUT / f"tune_{task}.jsonl").read_text(encoding="utf-8").splitlines()]
    return max(rows, key=lambda r: r["ap" if task == "w" else "accuracy"])


if __name__ == "__main__":
    {"w": tune_w, "d": tune_d}[sys.argv[1]]()
    print("best:", best(sys.argv[1]))
