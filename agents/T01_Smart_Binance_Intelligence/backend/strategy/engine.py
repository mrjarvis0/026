"""Decision engine with a lightweight self-learning parameter tuner."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from backend.analysis import indicators, signals
from backend.data import database as db
from backend.trading import performance
from backend import config as _cfg

# ---------------------------------------------------------------------------
# T03 Strategy Intelligence Hub — optional consensus overlay
# ---------------------------------------------------------------------------

def _t03_root() -> Path | None:
    """Locate T03 sibling directory using the fleet layout (agents/ siblings)."""
    t01_root = Path(__file__).resolve().parent.parent.parent
    candidate = t01_root.parent / "T03_Strategy_Intelligence_Hub"
    return candidate if candidate.is_dir() else None


def _t03_consensus(symbol: str | None = None) -> tuple[int, float]:
    """Return (net_direction, strength) from T03's 8 strategy agents for ``symbol``
    (default: config.T03_SYMBOL).

    net_direction: +1 (majority LONG), -1 (majority SHORT), 0 (neutral/chop)
    strength: fraction of strategies agreeing (0.0–1.0)
    Returns (0, 0.0) silently on any failure.
    """
    if not _cfg.T03_ENABLED:
        return 0, 0.0
    try:
        t03 = _t03_root()
        if t03 is None:
            return 0, 0.0
        t03_str = str(t03)
        if t03_str not in sys.path:
            sys.path.insert(0, t03_str)
        from bridge import scan_consensus  # noqa: PLC0415
        c = scan_consensus(symbol or _cfg.T03_SYMBOL, timeframe=_cfg.T03_TIMEFRAME, use_cache=True)
        total_active = c["long"] + c["short"]
        if total_active == 0:
            return 0, 0.0
        strength = max(c["long"], c["short"]) / max(total_active, 1)
        direction = 1 if c["bias"] == "LONG" else (-1 if c["bias"] == "SHORT" else 0)
        return direction, round(strength, 3)
    except Exception:
        return 0, 0.0


DEFAULT_PARAMS = {
    "rsi_buy": 45.0,
    "rsi_sell": 60.0,
    "net_threshold": 1.0,
    "macd_eps": 0.0002,
    "trend_band": 0.001,
    # Tuned by the loss-reflection engine (roadmap #16); all default to no-op so
    # behaviour is unchanged until a diagnosed losing streak adjusts them.
    "adx_min": 0.0,             # regime gate (block entries when ADX < this)
    "atr_stop_mult": 0.0,       # 0 = use config.ATR_STOP_MULT; >0 overrides (wider stops)
    "factor_weights": {},       # per-family score multipliers (down-weight a losing sub-signal)
}


def load_params() -> dict:
    raw = db.get_state("strategy_params")
    if raw:
        try:
            p = dict(DEFAULT_PARAMS)
            loaded = json.loads(raw)
            # migrate away from the old min_confidence key
            loaded.pop("min_confidence", None)
            p.update(loaded)
            return p
        except json.JSONDecodeError:
            pass
    return dict(DEFAULT_PARAMS)


def _describe_change(old: dict, new: dict) -> str:
    """One-line diff of two param snapshots, e.g. 'net_threshold 1.0->1.1, adx_min 0->5'."""
    parts = []
    for k in DEFAULT_PARAMS:
        o, n = old.get(k), new.get(k)
        if o != n:
            parts.append(f"{k} {o}->{n}")
    return ", ".join(parts) or "params updated"


def save_params(params: dict, source: str = "manual", reason: str = "") -> None:
    """Persist tuned params, and journal the change in param_history (F3) — but
    only when the snapshot actually differs, so read-only reloads make no noise."""
    old = load_params()
    save = {k: params[k] for k in DEFAULT_PARAMS if k in params}
    db.set_state("strategy_params", json.dumps(save))
    new = load_params()
    if new != old:
        db.insert_param_history(source, reason or _describe_change(old, new),
                                json.dumps(new))


def apply_t03_veto(sig: signals.Signal, symbol: str) -> signals.Signal:
    """T03 soft veto on an ENTRY: if T03's 8-strategy consensus for ``symbol`` strongly
    opposes a buy (SHORT majority, strength >= 0.75), hold instead. An exit is never
    vetoed — that would trap the bot in a position it wants out of. Never raises
    confidence; T03 is optional and fails silent (no veto) when unavailable.
    """
    if sig.action != "buy" or not _cfg.T03_ENABLED:
        return sig
    t3_dir, t3_str = _t03_consensus(symbol)
    if t3_dir == 0:
        return sig
    details = {**(sig.details or {}), "t03_direction": t3_dir, "t03_strength": t3_str}
    if t3_dir < 0 and t3_str >= 0.75:
        return signals.Signal(
            action="hold", confidence=0.0,
            reason=f"T03 veto: buy blocked (T03 SHORT strength={t3_str:.2f})",
            price=sig.price, details={**details, "t03_veto": True},
        )
    return signals.Signal(action=sig.action, confidence=sig.confidence, reason=sig.reason,
                          price=sig.price, details={**details, "t03_agrees": t3_dir > 0})


def predict_scenarios(df) -> dict:
    """Foresight telemetry: what a conservative / standard / aggressive threshold
    would each decide on the current bar. **Non-acting** — the bot always trades on
    the standard tuned signal (bot.py). This just surfaces "aggressive would buy,
    standard holds" on the dashboard, without the earlier version's bug where it
    silently acted on the loosest threshold (confidence is threshold-independent,
    so a confidence sort there was a no-op that always picked 'aggressive')."""
    base = load_params()
    variants = {
        "conservative": dict(base, net_threshold=base["net_threshold"] + 0.5),
        "standard": base,
        "aggressive": dict(base, net_threshold=max(1.0, base["net_threshold"] - 0.5)),
    }
    out = {}
    for name, pp in variants.items():
        sig = signals.generate_signal(df, pp)
        out[name] = {
            "action": sig.action,
            "net": sig.details.get("net_score"),
            "threshold": round(pp["net_threshold"], 2),
            "confidence": round(sig.confidence, 2),
        }
    return out


# The entry bar stays inside this band: above ~2.5 the common setups never fire again.
THRESHOLD_MIN, THRESHOLD_MAX = 1.0, 2.5
TUNE_WINDOW = 20        # judge the recent trades, not the whole history
IDLE_RELAX_HOURS = 24
IDLE_DEADLOCK_DAYS = 7


def self_tune() -> dict:
    """Adjust the net-score threshold from the RECENT paper trades.

    Losing money lately -> demand a stronger score; making money -> loosen a little.
    Judging all-time accuracy (as before) could only ever raise the bar.
    """
    metrics = performance.compute_metrics("paper")
    params = load_params()
    total = metrics["total_trades"]
    last = int(db.get_state("tune_last_trades", "0") or 0)

    # Learn once per newly-closed trade, never on wall-clock alone: if no new
    # trade has closed since the last tune, leave the threshold untouched.
    if total < 10 or total <= last:
        return params
    db.set_state("tune_last_trades", str(total))

    recent = [t["pnl"] or 0.0 for t in db.get_closed_trades(mode="paper", limit=TUNE_WINDOW)
              if t.get("exit_reason") != "reset"]
    if not recent:
        return params
    acc = 100.0 * sum(p > 0 for p in recent) / len(recent)
    average = sum(recent) / len(recent)
    before = params["net_threshold"]
    step = 0.1 if average <= 0 else -0.05
    params["net_threshold"] = round(min(THRESHOLD_MAX, max(THRESHOLD_MIN, before + step)), 4)

    save_params(params, source="self_tune",
                reason=(f"last {len(recent)} paper trades: accuracy {acc:.1f}%, average {average:+.2f}: "
                        f"net_threshold {before:.2f}->{params['net_threshold']:.2f}"))
    return params


def relax_if_idle() -> dict:
    """No trade for a day means the filters may have closed the door: open them one step
    (at most once a day). Without this nothing could ever loosen once trading stopped."""
    params = load_params()
    if db.get_open_trades(mode="paper"):
        return params
    done = [t for t in db.get_closed_trades(mode="paper", limit=5) if t.get("exit_reason") != "reset"]
    marks = [t["closed_at"] for t in done if t.get("closed_at")]
    now = datetime.now(timezone.utc)
    last_trade = max(marks, default="")
    # a fee-gate block means signals do fire: the threshold is not what is keeping us out
    latest = max(last_trade, db.get_state("last_relax_at") or "", db.get_state("last_fee_block_at") or "")
    if latest and (now - datetime.fromisoformat(latest)).total_seconds() < IDLE_RELAX_HOURS * 3600:
        return params
    db.set_state("last_relax_at", now.isoformat())

    params["net_threshold"] = round(max(THRESHOLD_MIN, params["net_threshold"] - 0.1), 4)
    # what reflection learned from losses is only undone after a whole silent week
    if last_trade and (now - datetime.fromisoformat(last_trade)).total_seconds() >= IDLE_DEADLOCK_DAYS * 86400:
        params["adx_min"] = max(0.0, float(params.get("adx_min") or 0.0) - 5.0)
        params["factor_weights"] = {k: round(min(1.0, v + 0.1), 2)
                                    for k, v in (params.get("factor_weights") or {}).items()}
    save_params(params, source="idle_relax",
                reason=f"no paper trade for {IDLE_RELAX_HOURS} h: filters opened one step")
    return params
