"""The rule book for the Market screen: what each rule says about a coin now, and the book itself to read."""


def now(args, ask=None):
    if ask is None:
        from agents.A009_Technical_Pattern_Intelligence.cli import rules as ask
    return ask(str(args["symbol"]).replace("/", ""), str(args["tf"]), str(args.get("market", "spot")))


def book(root, engine=None):
    """Every rule with its text, what the code does with it, and its exam per timeframe."""
    if engine is None:
        from agents.A009_Technical_Pattern_Intelligence.rulebook import engine
    why, exam, out = engine.not_coded(root), engine.exam(root), []
    for rid, info in engine.catalog(root).items():
        r = engine.RULES.get(rid)
        out.append({"id": rid, "name": info["name"], "group": info["group"], "text": info["text"], "kind": r.kind if r else why.get(rid, ["", ""])[0], "why": None if r else why.get(rid, ["", ""])[1],
                    "exam": {tf: {"verdict": engine.verdict(rid, tf, root), **{k: x[rid][k] for k in ("n", "net", "net_lo", "net_hi")}} for tf, x in exam.items() if rid in x}})
    return {"rules": out, "coded": len(engine.RULES), "passed": [[rid, tf] for tf in exam for rid in engine.RULES if engine.may_trade(rid, tf, root)], "examined": bool(exam)}
