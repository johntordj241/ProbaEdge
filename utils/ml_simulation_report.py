"""Read-only presentation of pre-match simulations."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STATUSES = {"pending": "En attente", "settled": "Score final", "excluded": "Exclu"}
MARKETS = {"home": "1 (domicile)", "draw": "N (nul)", "away": "2 (extérieur)"}
try:
    DISPLAY_TZ = ZoneInfo("Europe/Paris")
except ZoneInfoNotFoundError:
    from datetime import timezone
    DISPLAY_TZ = timezone.utc

def _date(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(DISPLAY_TZ).strftime("%d/%m/%Y %H:%M %Z")

def _value(value, yes, no):
    return yes if value is True else no if value is False else "—"

def _score(h, a):
    return f"{h}–{a}" if type(h) is int and type(a) is int else "—"

def format_row(row):
    fid, lid, fixture, league, kickoff, entered, picks, probs, h, a, status = row
    picks, probs = json.loads(picks), json.loads(probs)
    expected = probs.get("top_score")
    return {
        "Match": fixture or f"Match #{fid}",
        "Compétition": league or f"Compétition #{lid}",
        "Coup d’envoi": _date(kickoff),
        "Prévision enregistrée": _date(entered),
        "1N2": MARKETS.get(picks.get("1x2"), "—"),
        "Total de buts": _value(picks.get("over_2_5"), "Plus de 2,5", "Moins de 2,5"),
        "Les deux marquent": _value(picks.get("btts_yes"), "Oui", "Non"),
        "Score prévu": _score(*expected) if isinstance(expected, list) and len(expected) == 2 else "—",
        "Score réel": _score(h, a) if status == "settled" else "—",
        "Statut": STATUSES.get(status, "Inconnu"),
    }

def read_journal(path: Path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        db.execute("BEGIN")
        counts = dict(db.execute("SELECT status, COUNT(*) FROM simulations GROUP BY status"))
        competitions = db.execute("SELECT COUNT(DISTINCT league_id) FROM simulations").fetchone()[0]
        labels = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_fixtures'").fetchone()
        names = "f.match_name, f.league_name" if labels else "NULL, NULL"
        join = "LEFT JOIN simulation_fixtures f ON f.fixture_id=s.fixture_id" if labels else ""
        rows = db.execute(f"""SELECT s.fixture_id,s.league_id,{names},
            s.kickoff,s.recorded_at,s.picks,s.probabilities,s.home_goals,s.away_goals,s.status
            FROM simulations s {join} ORDER BY julianday(s.kickoff) DESC, s.fixture_id DESC LIMIT 500""")
        return counts, competitions, [format_row(row) for row in rows]

def demo_rows():
    return [format_row(row) for row in [
        (1, 1, "Club Horizon – Union Rivage", "Ligue de démonstration", "2026-01-03T19:00:00+00:00", "2026-01-03T14:00:00+00:00", '{"1x2":"home","over_2_5":true,"btts_yes":true}', '{"top_score":[2,1]}', 2, 1, "settled"),
        (2, 1, "Sporting des Pins – Atlas FC", "Ligue de démonstration", "2026-01-04T17:00:00+00:00", "2026-01-04T11:00:00+00:00", '{"1x2":"draw","over_2_5":false,"btts_yes":true}', '{"top_score":[1,1]}', None, None, "pending"),
    ]]
