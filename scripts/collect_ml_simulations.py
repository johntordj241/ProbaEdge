"""Collect explicit pre-match simulations; never place bets or modify legacy history.

Run from the project root: python -m scripts.collect_ml_simulations [--dry-run]
"""
import argparse
import json
import logging
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from utils import api_calls
from utils.prediction_model import (
    apply_context_adjustments,
    expected_goals_from_standings, project_match_outcome,
)
from utils.profile import get_favorite_competitions

DB = Path("data/ml_simulations.sqlite3")
VERSION = "prematch_poisson_elo_v1"
LOG = logging.getLogger(__name__)


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS simulations (
        fixture_id INTEGER PRIMARY KEY, league_id INTEGER NOT NULL,
        kickoff TEXT NOT NULL, recorded_at TEXT NOT NULL, model TEXT NOT NULL,
        probabilities TEXT NOT NULL, picks TEXT NOT NULL,
        home_goals INTEGER, away_goals INTEGER, settled_at TEXT,
        outcomes TEXT, status TEXT NOT NULL DEFAULT 'pending',
        CHECK (recorded_at < kickoff)
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS simulation_fixtures (
        fixture_id INTEGER PRIMARY KEY, match_name TEXT, league_name TEXT
    )""")


def remember_fixture(db, row):
    teams = row.get("teams") or {}
    home = (teams.get("home") or {}).get("name")
    away = (teams.get("away") or {}).get("name")
    league = (row.get("league") or {}).get("name")
    if home and away:
        db.execute("""INSERT OR REPLACE INTO simulation_fixtures
            (fixture_id, match_name, league_name) VALUES (?, ?, ?)""",
            (row["fixture"]["id"], f"{home} – {away}", league))


def utc(value):
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Timezone required")
    return d.astimezone(timezone.utc)


def rows(payload):
    return payload if isinstance(payload, list) else []


def predict(fixture, standings):
    teams = fixture["teams"]
    h, a = teams["home"], teams["away"]
    ids = {x.get("team", {}).get("id") for x in standings}
    if h["id"] not in ids or a["id"] not in ids:
        return None  # no synthetic standings for an uncovered cup
    home, away, _ = expected_goals_from_standings(standings, h["id"], a["id"], h["name"], a["name"])
    ctx = apply_context_adjustments(home, away, fixture)
    probs, scores, _ = project_match_outcome(home, away, status_short="NS", context_adjustments=ctx)
    # Do not use a serialized calibration model from an incompatible sklearn runtime.
    result = {k: float(probs[k]) for k in ("home", "draw", "away")}
    result["over_2_5"] = float(probs["over_2_5"])
    result["btts_yes"] = float(probs["btts_yes"])
    if any(not math.isfinite(x) or not 0 <= x <= 1 for x in result.values()):
        return None
    if scores:
        result["top_score"] = list(scores[0]["score"])
    return result


def selections(probs):
    return {
        "1x2": max(("home", "draw", "away"), key=probs.__getitem__),
        "over_2_5": probs["over_2_5"] >= 0.5,
        "btts_yes": probs["btts_yes"] >= 0.5,
    }


def record(db, row, probabilities, now):
    fixture = row["fixture"]
    kickoff = utc(fixture["date"])
    if fixture["status"]["short"] != "NS" or kickoff <= now:
        return 0
    return db.execute("""INSERT OR IGNORE INTO simulations
        (fixture_id, league_id, kickoff, recorded_at, model, probabilities, picks)
        VALUES (?, ?, ?, ?, ?, ?, ?)""", (
        fixture["id"], row["league"]["id"], kickoff.isoformat(), now.isoformat(), VERSION,
        json.dumps(probabilities, allow_nan=False), json.dumps(selections(probabilities)),
    )).rowcount


def settle(db, row, now):
    f = row["fixture"]
    status = f["status"]["short"]
    existing = db.execute("SELECT picks, kickoff, probabilities FROM simulations WHERE fixture_id=? AND status='pending'", (f["id"],)).fetchone()
    if not existing or utc(existing[1]) >= now:
        return 0
    if status in {"CANC", "ABD", "AWD", "WO", "AET", "PEN"}:
        db.execute("UPDATE simulations SET status='excluded', settled_at=? WHERE fixture_id=?", (now.isoformat(), f["id"]))
        return 0
    if status != "FT":
        return 0
    goals = (row.get("score") or {}).get("fulltime") or row.get("goals") or {}
    h, a = goals.get("home"), goals.get("away")
    if type(h) is not int or type(a) is not int or min(h,a) < 0:
        return 0
    picks = json.loads(existing[0]); probs = json.loads(existing[2])
    outcome = {"1x2": picks["1x2"] == ("home" if h > a else "away" if a > h else "draw"),
               "over_2_5": picks["over_2_5"] == (h+a >= 3),
               "btts_yes": picks["btts_yes"] == (h > 0 and a > 0)}
    if "top_score" in probs:
        outcome["exact_score"] = probs["top_score"] == [h,a]
    return db.execute("""UPDATE simulations SET home_goals=?,away_goals=?,settled_at=?,outcomes=?,status='settled'
        WHERE fixture_id=? AND status='pending'""", (h,a,now.isoformat(),json.dumps(outcome),f["id"])).rowcount


def collect(db, favorites, *, api=api_calls, now=None):
    clock = (lambda: now) if now is not None else (lambda: datetime.now(timezone.utc))
    start = clock()
    ids = {int(f["league_id"]) for f in favorites}
    if not ids:
        raise RuntimeError("No favorite competitions configured")
    days = {(start + timedelta(days=n)).date().isoformat() for n in (0, 1, 2)}
    pending = db.execute("SELECT kickoff FROM simulations WHERE status='pending' AND kickoff < ?", (start.isoformat(),))
    days |= {utc(k[0]).date().isoformat() for k in pending if utc(k[0]) >= start - timedelta(days=14)}
    seen, standings_cache = set(), {}
    counts = dict(favorites=len(ids), competitions_seen=0, added=0, settled=0, no_standings=0, available=0, empty_days=0)
    competitions_seen = set()
    for day in sorted(days):
        day_rows = rows(api.get_fixtures_by_date(day))
        counts["empty_days"] += not bool(day_rows)
        for row in day_rows:
            league = row.get("league") or {}; f = row.get("fixture") or {}
            lid, fid, season = league.get("id"), f.get("id"), league.get("season")
            if lid not in ids or not fid or fid in seen:
                continue
            seen.add(fid); competitions_seen.add(lid)
            if db.execute("SELECT 1 FROM simulations WHERE fixture_id=?", (fid,)).fetchone():
                remember_fixture(db, row)
            status = (f.get("status") or {}).get("short")
            if status != "NS":
                counts["settled"] += settle(db,row,clock())
                continue
            try:
                if utc(f.get("date") or "") <= clock() or not season:
                    continue
            except ValueError:
                continue
            counts["available"] += 1
            if db.execute("SELECT 1 FROM simulations WHERE fixture_id=?", (fid,)).fetchone():
                continue
            key = (lid,season)
            if key not in standings_cache:
                blocks = rows(api.get_standings(lid, season))
                groups = (blocks[0].get("league") or {}).get("standings", []) if blocks else []
                standings_cache[key] = [entry for group in groups for entry in group]
            try:
                probabilities = predict(row, standings_cache[key])
                if probabilities is None:
                    counts["no_standings"] += 1
                    continue
                added = record(db,row,probabilities,clock())
                counts["added"] += added
                if added:
                    remember_fixture(db, row)
            except (KeyError, ValueError, TypeError, ArithmeticError) as exc:
                LOG.warning("Fixture %s skipped: %s", fid, type(exc).__name__)
    counts["competitions_seen"] = len(competitions_seen)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="No persisted simulation writes")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with sqlite3.connect(":memory:" if args.dry_run else DB, timeout=25) as db:
        schema(db)
        counts = collect(db, get_favorite_competitions())
    if counts["empty_days"] == 3 and not counts["competitions_seen"]:
        LOG.error("No calendar data returned for the collection window")
        raise SystemExit(2)
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
