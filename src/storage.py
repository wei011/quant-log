"""
Run storage: ~/.quant-log/runs/<id>.json
Each run is a self-contained JSON file. No database required.
"""
import json
import os
import time
import uuid
from typing import Optional

STORE_DIR = os.path.expanduser("~/.quant-log/runs")


def _ensure_dir():
    os.makedirs(STORE_DIR, exist_ok=True)


def save_run(
    name: str,
    metrics: dict,
    code: str = "",
    params: dict = None,
    notes: str = "",
    platform: str = "joinquant",
    backtest_start: str = "",
    backtest_end: str = "",
    tags: list = None,
) -> dict:
    _ensure_dir()
    run_id = "run_" + uuid.uuid4().hex[:8]
    run = {
        "id": run_id,
        "name": name,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "platform": platform,
        "backtest_start": backtest_start,
        "backtest_end": backtest_end,
        "params": params or {},
        "metrics": _normalise_metrics(metrics),
        "code": code,
        "notes": notes,
        "tags": tags or [],
    }
    path = os.path.join(STORE_DIR, f"{run_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, ensure_ascii=False, indent=2)
    return run


def load_run(run_id: str) -> Optional[dict]:
    path = os.path.join(STORE_DIR, f"{run_id}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def list_runs(tag: str = None) -> list:
    _ensure_dir()
    runs = []
    for fname in sorted(os.listdir(STORE_DIR)):
        if not fname.endswith(".json"):
            continue
        with open(os.path.join(STORE_DIR, fname), encoding="utf-8") as f:
            run = json.load(f)
        if tag and tag not in run.get("tags", []):
            continue
        runs.append(run)
    return sorted(runs, key=lambda r: r["created_at"], reverse=True)


def delete_run(run_id: str) -> bool:
    path = os.path.join(STORE_DIR, f"{run_id}.json")
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


def update_notes(run_id: str, notes: str) -> bool:
    run = load_run(run_id)
    if not run:
        return False
    run["notes"] = notes
    path = os.path.join(STORE_DIR, f"{run_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, ensure_ascii=False, indent=2)
    return True


# ── metric normalisation ──────────────────────────────────────────────────────

METRIC_ALIASES = {
    # annualized return
    "annual_return": "annualized_return",
    "ann_return": "annualized_return",
    "年化收益": "annualized_return",
    "年化收益率": "annualized_return",
    # sharpe
    "sharpe_ratio": "sharpe",
    "夏普比率": "sharpe",
    "夏普": "sharpe",
    # max drawdown
    "max_drawdown": "max_drawdown",
    "最大回撤": "max_drawdown",
    "mdd": "max_drawdown",
    # total return
    "total_return": "total_return",
    "累计收益": "total_return",
    "cumulative_return": "total_return",
    # win rate
    "win_rate": "win_rate",
    "胜率": "win_rate",
    # alpha / beta
    "alpha": "alpha",
    "beta": "beta",
    # volatility
    "volatility": "volatility",
    "年化波动率": "volatility",
    # calmar
    "calmar": "calmar",
    "calmar_ratio": "calmar",
    # sortino
    "sortino": "sortino",
    "sortino_ratio": "sortino",
}

KEY_METRICS = [
    "annualized_return", "total_return", "sharpe", "max_drawdown",
    "win_rate", "volatility", "alpha", "beta", "calmar", "sortino",
]


def _normalise_metrics(raw: dict) -> dict:
    out = {}
    for k, v in raw.items():
        canonical = METRIC_ALIASES.get(k, k)
        if isinstance(v, str):
            v = v.rstrip("%")
            try:
                v = float(v)
                # heuristic: if >1 and looks like a percentage
                if canonical in ("annualized_return", "total_return", "win_rate",
                                  "max_drawdown", "volatility") and abs(v) > 1:
                    v = v / 100.0
            except ValueError:
                pass
        out[canonical] = v
    return out
