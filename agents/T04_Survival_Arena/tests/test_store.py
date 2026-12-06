from agents.T04_Survival_Arena.core.store import Store

ROW = {"ts": "2026-12-05T00:00:00Z", "bot_id": "bot_x", "kind": "cheat", "strategy": "trend",
       "detail": "blackboard mutated", "bot_gain": 0.0, "our_cost": 0.0, "provenance": "grandmaster"}


def test_diary_round_trip(tmp_path):
    s = Store(str(tmp_path / "a.db"))
    s.add_bot("bot_x", "trend", {"t": 0.02})
    s.record_diary(ROW)
    s.record_many([dict(ROW, kind="death", bot_id="bot_y")])
    cheats = s.diary(kind="cheat")
    assert len(cheats) == 1 and cheats[0]["bot_id"] == "bot_x"
    assert [r["bot_id"] for r in s.diary()] == ["bot_y", "bot_x"]  # newest first
    assert s.counts() == {"cheat": 1, "death": 1}
    assert s.bots()[0]["params"] == {"t": 0.02} and s.bots()[0]["created_at"]
    s.reset()
    assert s.diary() == [] and s.bots() == []
