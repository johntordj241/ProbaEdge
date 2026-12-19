from datetime import datetime, timezone
import json
import sqlite3

from scripts.collect_ml_simulations import collect, record, schema, settle

NOW = datetime(2026, 12, 17, 18, tzinfo=timezone.utc)
LATER = datetime(2026, 12, 17, 22, tzinfo=timezone.utc)
PROBS = {"home": .55, "draw": .2, "away": .25, "over_2_5": .64, "btts_yes": .44, "top_score": [2, 1]}


def fixture(status="NS", lid=61, fid=42):
    return {"fixture": {"id": fid, "date": "2026-12-17T20:00:00+00:00", "status": {"short": status}},
            "league": {"id": lid, "season": 2026}, "goals": {"home": 2, "away": 1}}


def test_automated_capture_and_settlement(monkeypatch):
    class Api:
        finished = False

        def get_fixtures_by_date(self, day):
            return [fixture("FT" if self.finished else "NS"), fixture(lid=99, fid=99)]

        def get_standings(self, *args):
            return []

    monkeypatch.setattr("scripts.collect_ml_simulations.predict", lambda *a: PROBS)
    with sqlite3.connect(":memory:") as db:
        schema(db); api = Api(); fav = [{"league_id": 61}]
        assert collect(db, fav, api=api, now=NOW)["added"] == 1
        assert collect(db, fav, api=api, now=NOW)["added"] == 0
        api.finished = True
        assert collect(db, fav, api=api, now=LATER)["settled"] == 1
        assert collect(db, fav, api=api, now=LATER)["settled"] == 0
        payload, state = db.execute("SELECT outcomes, status FROM simulations").fetchone()
        assert state == "settled"
        assert json.loads(payload) == {"1x2": True, "over_2_5": True, "btts_yes": False, "exact_score": True}


def test_no_retroactive_prediction_or_premature_settlement():
    with sqlite3.connect(":memory:") as db:
        schema(db)
        assert record(db, fixture(), PROBS, LATER) == 0
        assert record(db, fixture("FT"), PROBS, NOW) == 0
        assert record(db, fixture(), PROBS, NOW) == 1
        assert settle(db, fixture("FT"), NOW) == 0
        assert settle(db, fixture("PEN"), LATER) == 0
        assert db.execute("SELECT status FROM simulations").fetchone() == ("excluded",)
