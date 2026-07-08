"""
Side-by-side comparison of two runs.
Returns structured diff usable by webapp and AI context generator.
"""
from src.storage import KEY_METRICS


def compare_runs(run_a: dict, run_b: dict) -> dict:
    """Compare two runs; run_b is treated as the newer version."""
    ma = run_a.get("metrics", {})
    mb = run_b.get("metrics", {})

    diffs = []
    for key in KEY_METRICS:
        va = ma.get(key)
        vb = mb.get(key)
        if va is None and vb is None:
            continue
        diff = None
        pct_change = None
        better = None
        if va is not None and vb is not None:
            diff = vb - va
            pct_change = (diff / abs(va) * 100) if va != 0 else None
            # higher is better for most metrics; lower (more negative) is worse for drawdown
            better = _is_better(key, va, vb)
        diffs.append({
            "metric": key,
            "a": va,
            "b": vb,
            "diff": diff,
            "pct_change": round(pct_change, 2) if pct_change is not None else None,
            "better": better,
        })

    return {
        "run_a": {"id": run_a["id"], "name": run_a["name"],
                  "created_at": run_a["created_at"]},
        "run_b": {"id": run_b["id"], "name": run_b["name"],
                  "created_at": run_b["created_at"]},
        "diffs": diffs,
        "summary": _summary(diffs),
    }


def _is_better(metric: str, va: float, vb: float) -> bool:
    """True if vb is better than va for this metric."""
    lower_is_better = {"max_drawdown", "volatility", "beta"}
    if metric in lower_is_better:
        return vb > va  # drawdown is negative, so larger (less negative) = better
    return vb > va


def _summary(diffs: list) -> str:
    improved = sum(1 for d in diffs if d.get("better") is True)
    worsened = sum(1 for d in diffs if d.get("better") is False)
    total = improved + worsened
    if total == 0:
        return "无可比指标"
    return f"{total}项有效指标中，{improved}项改善，{worsened}项下降"
