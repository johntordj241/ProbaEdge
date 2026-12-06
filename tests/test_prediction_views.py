from contextlib import nullcontext
from types import SimpleNamespace

import pandas as pd

from utils import predictions_journalist as journalist
from utils import smart_recommendations as recommendations


def test_ranked_list_displays_missing_ml_confidence(monkeypatch):
    monkeypatch.setattr(recommendations, "get_ml_confidence", lambda row: row["confidence"])
    matches = [
        {"home_team": "Sans score", "confidence": None},
        {"home_team": "Avec score", "confidence": 72.0},
    ]
    ranked, display = recommendations.get_top_recommendations(
        matches, filter_type="ALL_RANKED"
    )
    assert [match["home_team"] for match in ranked] == ["Avec score", "Sans score"]
    assert display["Confiance ML"].tolist() == ["72.0%", "Non disponible"]


def test_auto_selection_does_not_choose_match_without_ml_confidence(monkeypatch):
    notices = []
    ui = SimpleNamespace(
        markdown=lambda *args: None,
        subheader=lambda *args: None,
        columns=lambda count: [nullcontext() for _ in range(count)],
        slider=lambda *args, **kwargs: 1,
        selectbox=lambda *args, **kwargs: "ALL_RANKED",
        checkbox=lambda *args, **kwargs: True,
        dataframe=lambda *args, **kwargs: None,
        info=notices.append,
    )
    monkeypatch.setattr(recommendations, "st", ui)
    monkeypatch.setattr(recommendations, "get_ml_confidence", lambda row: None)
    assert recommendations.render_smart_recommendations_ui([{"home_team": "Sans score"}]) is None
    assert notices and "manuellement" in notices[0]


def test_journalist_ignores_incomplete_team_rows(monkeypatch):
    frame = pd.DataFrame(
        {
            "home_team": [" Marseille ", float("nan"), "Sans date", 42.0],
            "away_team": [" Nice ", "Lyon", "Lens", "Monaco"],
            "fixture_date": ["2026-01-03", "2026-01-04", None, "2026-01-05"],
            "prob_home": [0.4, 0.4, 0.4, 0.4],
            "prob_draw": [0.3, 0.3, 0.3, 0.3],
            "prob_away": [0.3, 0.3, 0.3, 0.3],
            "main_pick": ["home", "home", "home", "home"],
        }
    )
    options = []
    rendered = []
    errors = []

    def selectbox(_label, options_arg=None, **kwargs):
        values = kwargs.get("options", options_arg)
        options.append(values)
        return values[0]

    ui = SimpleNamespace(
        markdown=rendered.append,
        subheader=lambda *args: None,
        columns=lambda count: [nullcontext() for _ in range(count)],
        selectbox=selectbox,
        button=lambda *args, **kwargs: True,
        error=errors.append,
    )
    monkeypatch.setattr(journalist, "st", ui)
    monkeypatch.setattr(journalist, "_original_show_predictions", lambda *args: None)
    monkeypatch.setattr(journalist.pd, "read_csv", lambda *args: frame.copy())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    journalist.show_predictions_with_journalist()
    assert options == [["Marseille"], ["Nice"]]
    assert errors == []
    assert any("Historique H2H" in text and "vs Nice" in text for text in rendered)
