"""Writes docs/rules/STATUS.md (what every rule may do and what the exam said) and checks the book against the code.

    python research/rules/publish.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agents.A009_Technical_Pattern_Intelligence.rulebook import engine  # noqa: E402
from agents.A009_Technical_Pattern_Intelligence.rulebook.series import RULES  # noqa: E402

KIND = {"event": "ek candle par", "state": "lagataar", "note": "halat"}
VERDICT = {"passed": "**PASS**", "loses": "nuksaan", "no edge": "fayda saabit nahi", "too few": "misaal kam", "not tested": "test nahi hua"}
ROLE = {"chart": "naksha", "target": "target / naap", "safety": "suraksha", "same": "doosre rule me", "judgement": "code nahi: marzi ka naap", "no_data": "code nahi: data nahi",
        "no_proof": "code nahi: saboot nahi", "method": "test ka tareeka"}
TFS = ("1h", "4h", "1d")


def cell(rid, tf, exam):
    x = exam.get(tf, {}).get(rid)
    return "-" if not x else f"{x['net']:+.2f} R, {VERDICT[engine.verdict(rid, tf)]}"


def status():
    book, why, exam = engine.catalog(), engine.not_coded(), engine.exam()
    assert set(book) == set(RULES) | set(why) and not set(RULES) & set(why), "docs/rules, the code and config/rules/rules.json disagree"
    sided = [r for r in RULES if RULES[r].kind != "note"]
    count = {v: sum(engine.verdict(r, tf) == v for r in sided for tf in TFS) for v in VERDICT}
    ok = [f"{r} ({book[r]['name']}) {tf}" for tf in TFS for r in sided if engine.may_trade(r, tf)]
    lines = ["# Har rule ka haal", "", "Ye file `research/rules/publish.py` khud banata hai, haath se mat badlo.", "",
             f"- Book me **{len(book)} rules**. Code me **{len(RULES)}**: {len(sided)} disha batate hain, {len(RULES) - len(sided)} sirf halat. Baaki {len(why)} ka kaaran neeche likha hai.",
             f"- **Exam:** har disha wala rule, {json.loads((ROOT / 'research/rules/results.json').read_text(encoding='utf-8'))['coins'] if exam else 0} coins, 2 saal, 1h / 4h / 1d, fees jod kar. Sabka trade ek jaisa: stop 2 ATR, target 4 ATR.",
             f"- **Natija:** PASS {count['passed']}, nuksaan {count['loses']}, fayda saabit nahi {count['no edge']}, misaal kam {count['too few']} (rule × timeframe).",
             f"- **Trade ka ishara dene ka haq:** {', '.join(ok) if ok else 'abhi kisi rule ko nahi'}. PASS hone par bhi sirf paper.",
             "- `R` = ek trade me lagaya risk. Number = fees ke baad har trade ka average.", ""]
    group = None
    for rid, info in book.items():
        if info["group"] != group:
            group = info["group"]
            lines += ["", f"## {group}", "", "| Rule | Naam | Kaam | 1h | 4h | 1d |", "|---|---|---|---|---|---|"]
        link = f"[{rid}]({info['file']})"
        if rid in why:
            role, reason = why[rid]
            lines.append(f"| {link} | {info['name']} | {ROLE[role]} | {reason} | | |")
        elif RULES[rid].kind == "note":
            lines.append(f"| {link} | {info['name']} | code: halat | disha nahi batata, isliye exam nahi | | |")
        else:
            lines.append(f"| {link} | {info['name']} | code: {KIND[RULES[rid].kind]} | " + " | ".join(cell(rid, tf, exam) for tf in TFS) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (ROOT / "docs" / "rules" / "STATUS.md").write_text(status(), encoding="utf-8", newline="\n")
    print("STATUS.md written")
