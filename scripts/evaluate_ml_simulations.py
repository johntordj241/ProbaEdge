"""Evaluate pre-kickoff 1X2 simulations against a fixed uniform reference."""
import argparse
import json
import math
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

OUTCOMES = ("home", "draw", "away")


def evaluate(path: Path, since: str):
    """Report each model separately; lower multiclass Brier is better (range 0–2)."""
    date = datetime.fromisoformat(since)
    if date.tzinfo is None:
        raise ValueError("--since must include a timezone, e.g. +00:00")
    models = defaultdict(list)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("""
            SELECT model, probabilities, picks, home_goals, away_goals
            FROM simulations
            WHERE status='settled' AND typeof(home_goals)='integer'
              AND typeof(away_goals)='integer' AND MIN(home_goals,away_goals)>=0
              AND julianday(recorded_at)<julianday(kickoff)
              AND julianday(kickoff)<julianday(settled_at)
              AND julianday(kickoff)>=julianday(?)
        """, (date.isoformat(),))
        for model, probabilities, picks, home, away in rows:
            try:
                raw = json.loads(probabilities)
                values = [float(raw[k]) for k in OUTCOMES]
                pick = json.loads(picks)["1x2"]
                if not all(math.isfinite(x) and 0 <= x <= 1 for x in values):
                    continue
                if not math.isclose(sum(values), 1.0, abs_tol=0.001) or pick not in OUTCOMES:
                    continue
            except (TypeError, ValueError, KeyError):
                continue
            actual = "home" if home > away else "away" if away > home else "draw"
            brier = sum((p - (k == actual)) ** 2 for k, p in zip(OUTCOMES, values))
            models[model].append((pick == actual, brier))
    return {
        model: {"matchs": len(rows),
                "issues_correctes": sum(correct for correct, _ in rows),
                "brier": round(sum(brier for _, brier in rows) / len(rows), 6),
                "brier_reference_uniforme": round(2 / 3, 6),
                "moins_de_100_matchs": len(rows) < 100}
        for model, rows in sorted(models.items())
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/ml_simulations.sqlite3"))
    parser.add_argument("--since", required=True, help="First kickoff after training, ISO date and timezone")
    args = parser.parse_args()
    try:
        results = evaluate(args.db, args.since)
    except (ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
