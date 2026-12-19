from contextlib import closing
import sqlite3

import pytest

from scripts.evaluate_ml_simulations import evaluate


def test_evaluate_compares_only_valid_prematch_results(tmp_path):
    p = tmp_path / "test.sqlite3"
    with closing(sqlite3.connect(p)) as db:
        db.execute("""CREATE TABLE simulations
            (model, probabilities, picks, home_goals INTEGER, away_goals INTEGER,
             status, kickoff, recorded_at, settled_at)""")
        args = ("v1", '{"home":0.7,"draw":0.2,"away":0.1}', '{"1x2":"home"}', 1, 0,
                "settled", "2026-01-02T18:00:00+00:00")
        db.executemany("INSERT INTO simulations VALUES (?,?,?,?,?,?,?,?,?)", [
            (*args, "2026-01-02T17:00:00+00:00", "2026-01-02T20:00:00+00:00"),
            (*args, "2026-01-02T19:00:00+00:00", "2026-01-02T20:00:00+00:00"),
            (*args, "2026-01-02T17:00:00+00:00", "2026-01-02T16:00:00+00:00"),
        ])
        db.commit()
    stat = evaluate(p, "2026-01-01T00:00:00+00:00")["v1"]
    assert stat == {"matchs": 1, "issues_correctes": 1, "brier": 0.14,
                    "brier_reference_uniforme": 0.666667, "moins_de_100_matchs": True}
    assert evaluate(p, "2026-01-03T00:00:00+00:00") == {}
    with pytest.raises(ValueError):
        evaluate(p, "2026-01-01")
