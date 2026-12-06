from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone

import pytest

from utils.ml_collection import SOURCE, collect, export_finished, resolve_favorites

MODEL = "probaedge_predictions_v1_calibrated"

NOW = datetime(2026, 12, 6, 15, tzinfo=timezone.utc)
KICKOFF = NOW + timedelta(hours=5)


def fixture(fid, *, kickoff=KICKOFF, status="NS", league=61, season=2026, scores=None):
    return {
        "league": {"id": league, "season": season},
        "fixture": {"id": fid, "date": kickoff.isoformat(), "status": {"short": status}},
        "teams": {"home": {"id": 100, "name": "Domicile"}, "away": {"id": 200, "name": "Extérieur"}},
        "goals": scores or {"home": None, "away": None},
    }


def table(league, season):
    teams = [
        {"team": {"id": key}, "all": {"played": 10, "goals": {"for": gf, "against": ga}}}
        for key, gf, ga in [(100, 19, 10), (200, 11, 16)]
    ]
    return [{"league": {"id": league, "season": season, "standings": [teams]}}]


def project(row, standings, league, season, weights):
    assert len(standings) == 2
    return {
        "kickoff": row["fixture"]["date"],
        "home_team": "Domicile",
        "away_team": "Extérieur",
        "probabilities": {"home": 0.4, "draw": 0.3, "away": 0.3},
        "lambda_home": 1.4,
        "lambda_away": 1.2,
        "model_version": MODEL,
    }


def test_favorites_restrict_scope_and_resolve_explicit_and_active(tmp_path):
    profile = tmp_path / "profile.json"
    profile.write_text(json.dumps({"favorite_competitions": [
        {"league_id": 61, "season": 2026}, {"league_id": 39, "season": None},
        {"league_id": 61, "season": 2026}
    ]}))
    choices = lambda: [
        {"league": {"id": 39}, "seasons": [{"year": 2026, "current": True}]},
        {"league": {"id": 140}, "seasons": [{"year": 2026, "current": True}]},
    ]
    assert resolve_favorites(profile, current_leagues=choices) == [(61, 2026), (39, 2026)]


def test_empty_favorites_never_expand_to_all(tmp_path):
    profile = tmp_path / "profile.json"
    profile.write_text("{}")
    with pytest.raises(ValueError, match="Aucune compétition"):
        resolve_favorites(profile, current_leagues=lambda: pytest.fail("No network call expected"))


def test_only_upcoming_selected_matches_deduplicate_and_complete(tmp_path):
    db = tmp_path / "collect.sqlite3"
    phase = [fixture(1), fixture(1), fixture(90, league=62),
             fixture(91, kickoff=NOW, status="NS"), fixture(92, status="PST"),
             fixture(93, season=2025), fixture(94, kickoff=NOW + timedelta(days=2)),
             fixture(98, kickoff=NOW - timedelta(days=1), status="FT")]
    args = {"fixtures": lambda *_: phase, "standings": table, "projector": project}
    before = collect(db, [(61, 2026)], now=lambda: NOW, **args)
    assert before["changes"] == {"recorded_predictions": 1}
    again = collect(db, [(61, 2026)], now=lambda: NOW + timedelta(minutes=5), **args)
    assert again["changes"] == {}
    phase[0] = fixture(1, status="FT", scores={"home": 2, "away": 2})
    phase[1] = fixture(1, status="FT", scores={"home": 2, "away": 2})
    after = collect(db, [(61, 2026)], now=lambda: KICKOFF + timedelta(hours=3), **args)
    assert after["changes"] == {"recorded_results": 1}
    assert after["competitions"] == {"61:2026": {"predictions": 1, "finished": 1}}
    destination = tmp_path / "out.csv"
    assert export_finished(db, destination) == 1
    with destination.open(newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["fixture_id"] == "1"
    assert row["source"] == SOURCE and row["model_version"] == MODEL
    assert row["timestamp"] == NOW.isoformat() and row["result_winner"] == "draw"
    assert sum(float(row["prob_" + key]) for key in ("home", "draw", "away")) == pytest.approx(1.0)
    with pytest.raises(FileExistsError):
        export_finished(db, destination)


def test_refuse_result_if_actual_kickoff_precedes_snapshot(tmp_path):
    db = tmp_path / "collect.sqlite3"
    scope = [(61, 2026)]
    collect(db, scope, now=lambda: NOW, standings=table, projector=project, fixtures=lambda *_: [fixture(1)])
    ended = fixture(1, kickoff=NOW - timedelta(minutes=2), status="FT", scores={"home": 2, "away": 1})
    check = collect(db, scope, now=lambda: KICKOFF + timedelta(hours=3), fixtures=lambda *_: [ended])
    assert check["finished"] == 0
    assert check["changes"] == {"invalid_result": 1}


def test_missing_inputs_and_missed_kickoff_are_not_invented(tmp_path):
    db = tmp_path / "collect.sqlite3"
    scope = [(61, 2026)]
    missing = collect(db, scope, now=lambda: NOW, fixtures=lambda *_: [fixture(1)], standings=lambda *_: None, projector=project)
    assert missing["competitions"]["61:2026"]["predictions"] == 0
    times = iter((NOW, KICKOFF))
    late = collect(db, scope, now=lambda: next(times), standings=table, projector=project, fixtures=lambda *_: [fixture(1)])
    assert late["changes"] == {"missed_kickoff": 1}
    assert late["competitions"]["61:2026"]["predictions"] == 0

def test_collection_and_predictions_share_the_same_final_numbers(monkeypatch):
    from utils import prediction_model, predictions

    match = fixture(1)
    standings = table(61, 2026)[0]["league"]["standings"][0]
    monkeypatch.setattr(predictions, "_load_fixture_with_details", lambda *a, **k: (match, None, "api"))
    monkeypatch.setattr(predictions, "_get_projection_injuries", lambda *a: [])
    monkeypatch.setattr(predictions.weather, "is_available", lambda: False)
    monkeypatch.setattr(prediction_model, "get_match_ratings", lambda *a, **k: (1500, 1500, 0))
    monkeypatch.setattr(predictions, "calibrate_match_probabilities",
                        lambda probs, markets, meta=None: {"home": 0.431, "draw": 0.298, "away": 0.271})
    ui = predictions._compute_prediction_projection(
        match, predictions._status_details(match), standings, [], [], None
    )
    job = predictions.project_prematch_for_collection(match, standings, 61, 2026, None)
    assert job["probabilities"] == ui[5] == {"home": 0.431, "draw": 0.298, "away": 0.271}
    assert job["model_version"] == MODEL
    monkeypatch.setattr(predictions, "calibrate_match_probabilities", lambda probs, *a, **k: probs)
    fallback = predictions.project_prematch_for_collection(match, standings, 61, 2026, None)
    assert fallback["model_version"] == "probaedge_predictions_v1_base"
    match["fixture"]["status"]["short"] = "1H"
    assert predictions.project_prematch_for_collection(match, standings, 61, 2026, None) is None
