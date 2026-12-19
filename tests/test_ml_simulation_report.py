from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

from utils.ml_simulation_report import demo_rows, read_journal

def test_missing_journal_is_not_created(tmp_path):
    p = tmp_path / "missing.sqlite3"
    with pytest.raises(sqlite3.OperationalError):
        read_journal(p)
    assert not p.exists()

def test_reads_existing_journal_without_labels(tmp_path):
    p = tmp_path / "journal.sqlite3"
    with closing(sqlite3.connect(p)) as db:
        db.execute("CREATE TABLE simulations(fixture_id,league_id,kickoff,recorded_at,picks,probabilities,home_goals,away_goals,status)")
        db.execute("INSERT INTO simulations VALUES (1,2,?,?,?,?,?,?,?)", (
            "2026-01-01T18:00:00+00:00", "2026-01-01T17:00:00+00:00",
            '{"1x2":"home","over_2_5":false,"btts_yes":false}', '{"top_score":[1,0]}', 2, 0, "settled"))
        db.commit()
    before = p.read_bytes()
    counts, competitions, rows = read_journal(p)
    assert counts == {"settled": 1}
    assert competitions == 1
    assert (rows[0]["Match"], rows[0]["Score prévu"], rows[0]["Score réel"]) == ("Match #1", "1–0", "2–0")
    assert p.read_bytes() == before

def test_demo_distinguishes_pending_from_final():
    assert [(row["Statut"], row["Score réel"]) for row in demo_rows()] == [
        ("Score final", "2–1"), ("En attente", "—")
    ]
