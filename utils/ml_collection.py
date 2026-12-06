"""Prospective 1X2 data collection. No transactions, model writes or legacy history writes."""

from __future__ import annotations

import csv
import json
import math
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from . import api_calls
from .prediction_model import (
    aggregate_poisson_markets,
    compute_league_baseline,
    compute_team_strength,
    poisson_matrix,
)

SOURCE = "automatic_ml_collection"
MODEL = "standings_poisson_v1"
DEFAULT_DB = Path(".probaedge-ml") / "evaluation.sqlite3"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    fixture_id INTEGER PRIMARY KEY,
    league_id INTEGER NOT NULL,
    season INTEGER NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    fixture_date TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL,
    model_version TEXT NOT NULL,
    prob_home REAL NOT NULL,
    prob_draw REAL NOT NULL,
    prob_away REAL NOT NULL,
    feature_lambda_home REAL NOT NULL,
    feature_lambda_away REAL NOT NULL,
    result_winner TEXT,
    goals_home INTEGER,
    goals_away INTEGER,
    result_recorded_at TEXT,
    actual_fixture_date TEXT
)
"""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _date(value: Any) -> datetime | None:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def _positive_id(value: Any) -> int | None:
    try:
        return int(str(value)) if int(str(value)) > 0 else None
    except (TypeError, ValueError):
        return None


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _records(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def resolve_favorites(
    profile_path: Path, *, current_leagues: Callable[[], Any] | None = None
) -> list[tuple[int, int]]:
    """Read only explicitly saved favorites, not the full provider catalogue."""
    profile = json.loads(profile_path.read_text(encoding="utf-8-sig"))
    favorites = _records(_dict(profile).get("favorite_competitions"))
    season_by_league: dict[int, int] = {}
    if any(_positive_id(r.get("league_id")) and not _positive_id(r.get("season")) for r in favorites):
        fetch = current_leagues or (lambda: api_calls.get_leagues(current_only=True))
        for row in _records(fetch()):
            key = _positive_id(_dict(row.get("league")).get("id"))
            seasons = [
                year for entry in _records(row.get("seasons"))
                if entry.get("current") is True
                and (year := _positive_id(entry.get("year"))) is not None
            ]
            if key and len(seasons) == 1:
                season_by_league[key] = seasons[0]
    scopes: list[tuple[int, int]] = []
    for row in favorites:
        league = _positive_id(row.get("league_id"))
        if league is None:
            continue
        season = _positive_id(row.get("season")) or season_by_league.get(league)
        if season is None:
            raise ValueError(f"Saison active inconnue pour la compétition {league}.")
        scope = (league, season)
        if scope not in scopes:
            scopes.append(scope)
    if not scopes:
        raise ValueError("Aucune compétition favorite. Enregistrez-la dans Profil ou indiquez son ID et sa saison.")
    return scopes


def _standings(payload: Any, league_id: int, season: int) -> list[dict]:
    for row in _records(payload):
        league = _dict(row.get("league"))
        if (_positive_id(league.get("id")), _positive_id(league.get("season"))) != (league_id, season):
            continue
        groups = league.get("standings")
        if not isinstance(groups, list):
            return []
        rows = [team for group in groups for team in _records(group)]
        valid = []
        for team in rows:
            stats = _dict(team.get("all"))
            goals = _dict(stats.get("goals"))
            if (
                _positive_id(_dict(team.get("team")).get("id"))
                and _positive_id(stats.get("played"))
                and all(type(goals.get(key)) is int and goals[key] >= 0 for key in ("for", "against"))
            ):
                valid.append(team)
        return valid
    return []


def _project(standings: list[dict], teams: dict) -> tuple | None:
    sides = [_dict(teams.get(side)) for side in ("home", "away")]
    ids = [_positive_id(side.get("id")) for side in sides]
    names = [str(side.get("name") or "").strip() for side in sides]
    if not all(ids) or ids[0] == ids[1] or not all(names):
        return None
    by_id = {_positive_id(_dict(row.get("team")).get("id")): row for row in standings}
    if not all(i in by_id for i in ids):
        return None
    baseline = compute_league_baseline(standings)
    lambdas = []
    for i, advantage in enumerate((1.10, 1.0)):
        opp = by_id[ids[1 - i]]["all"]
        strength = compute_team_strength(
            by_id[ids[i]], ids[i], names[i], baseline,
            opponent_def=opp["goals"]["against"] / opp["played"],
            team_rating=1500.0, delta_elo=0.0, home_advantage=advantage, elo_alpha=0.0,
        )
        lambdas.append(strength.lambda_value)
    probs = aggregate_poisson_markets(poisson_matrix(*lambdas, mode="uni"))
    values = tuple(probs[side] for side in ("home", "draw", "away"))
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in values) or not math.isclose(sum(values), 1.0):
        return None
    return (*names, *values, *lambdas)


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(_SCHEMA)
    return conn


def collect(
    database: Path,
    scopes: list[tuple[int, int]],
    *,
    horizon_hours: int = 24,
    now: Callable[[], datetime] = utc_now,
    fixtures: Callable[[int, int], Any] | None = None,
    standings: Callable[[int, int], Any] | None = None,
) -> dict:
    if not scopes or any(not _positive_id(league) or not 1900 <= season <= 2100 for league, season in scopes):
        raise ValueError("Indiquez au moins une compétition et sa saison.")
    if not 1 <= horizon_hours <= 168:
        raise ValueError("La fenêtre doit être comprise entre 1 et 168 heures.")
    get_fixtures = fixtures or api_calls.get_fixtures
    get_standings = standings or api_calls.get_standings
    count: Counter = Counter()
    by_scope: dict[str, dict[str, int]] = {}
    with closing(_connect(database)) as conn:
        for league_id, season in dict.fromkeys(scopes):
            payload = get_fixtures(league_id, season)
            if not isinstance(payload, list):
                count["unavailable_fixtures"] += 1
                continue
            existing = {
                row[0]: row[1:] for row in conn.execute(
                    "SELECT fixture_id,timestamp,result_winner FROM snapshots WHERE league_id=? AND season=?",
                    (league_id, season),
                )
            }
            standings_rows: list[dict] | None = None
            for row in _records(payload):
                league = _dict(row.get("league"))
                if (_positive_id(league.get("id")), _positive_id(league.get("season"))) != (league_id, season):
                    continue
                fixture = _dict(row.get("fixture"))
                fixture_id = _positive_id(fixture.get("id"))
                kickoff = _date(fixture.get("date"))
                if fixture_id is None or kickoff is None:
                    continue
                status = str(_dict(fixture.get("status")).get("short") or "")
                prior = existing.get(fixture_id)
                if prior:
                    if status != "FT" or prior[1] is not None:
                        continue
                    captured = _date(prior[0])
                    goals = _dict(row.get("goals"))
                    home, away = goals.get("home"), goals.get("away")
                    as_of = now()
                    if not captured or not captured < kickoff <= as_of or any(
                        type(goal) is not int or goal < 0 for goal in (home, away)
                    ):
                        count["invalid_result"] += 1
                        continue
                    winner = "home" if home > away else "away" if away > home else "draw"
                    with conn:
                        updated = conn.execute(
                            """UPDATE snapshots
                               SET result_winner=?, goals_home=?, goals_away=?,
                                   result_recorded_at=?, actual_fixture_date=?
                               WHERE fixture_id=? AND result_winner IS NULL""",
                            (winner, home, away, as_of.isoformat(), kickoff.isoformat(), fixture_id),
                        ).rowcount
                    if updated:
                        existing[fixture_id] = (prior[0], winner)
                        count["recorded_results"] += 1
                    continue
                as_of = now()
                if status != "NS" or not as_of < kickoff <= as_of + timedelta(hours=horizon_hours):
                    continue
                if standings_rows is None:
                    standings_rows = _standings(get_standings(league_id, season), league_id, season)
                    if not standings_rows:
                        count["unavailable_standings"] += 1
                projection = _project(standings_rows, _dict(row.get("teams")))
                if projection is None:
                    count["missing_inputs"] += 1
                    continue
                captured = now()
                if captured >= kickoff:
                    count["missed_kickoff"] += 1
                    continue
                home, away, ph, pd, pa, lh, la = projection
                with conn:
                    inserted = conn.execute(
                        """INSERT INTO snapshots(
                            fixture_id,league_id,season,home_team,away_team,fixture_date,timestamp,
                            source,model_version,prob_home,prob_draw,prob_away,
                            feature_lambda_home,feature_lambda_away
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(fixture_id) DO NOTHING""",
                        (fixture_id, league_id, season, home, away, kickoff.isoformat(), captured.isoformat(),
                         SOURCE, MODEL, ph, pd, pa, lh, la),
                    ).rowcount
                if inserted:
                    existing[fixture_id] = (captured.isoformat(), None)
                    count["recorded_predictions"] += 1
        for league, season in dict.fromkeys(scopes):
            total, ready = conn.execute(
                "SELECT COUNT(*),COUNT(result_winner) FROM snapshots WHERE league_id=? AND season=?",
                (league, season),
            ).fetchone()
            by_scope[f"{league}:{season}"] = {"predictions": total, "finished": ready}
    return {"changes": dict(count), "competitions": by_scope,
            "finished": sum(value["finished"] for value in by_scope.values())}


def export_finished(database: Path, destination: Path) -> int:
    """Export a new file without overwriting an existing dataset."""
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        cursor = conn.execute(
            "SELECT * FROM snapshots WHERE result_winner IS NOT NULL ORDER BY actual_fixture_date,fixture_id"
        )
        with destination.open("x", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(col[0] for col in cursor.description)
            return sum(writer.writerow(row) > 0 for row in cursor)
