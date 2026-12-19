from pathlib import Path
import sqlite3

from utils.ml_simulation_report import STATUSES, demo_rows, read_journal


def show_simulation_journal(st):
    st.subheader("Simulations enregistrées avant match")
    st.caption("Aucune mise réelle. Ce journal ne réentraîne pas le modèle.")
    source = st.radio("Source du journal", ["Journal local", "Données de démonstration"], horizontal=True)
    if source == "Données de démonstration":
        st.info("Exemple fictif, non enregistré et exclu de toute mesure de performance.")
        rows = demo_rows()
    else:
        db = Path("data/ml_simulations.sqlite3")
        if not db.is_file():
            st.info("Aucune collecte locale disponible sur cette installation.")
            return
        try:
            counts, competitions, rows = read_journal(db)
        except (sqlite3.Error, ValueError, TypeError):
            st.warning("Impossible de lire le journal local pour le moment.")
            return
        a, b, c = st.columns(3)
        a.metric("En attente", counts.get("pending", 0))
        b.metric("Scores finaux", counts.get("settled", 0))
        c.metric("Compétitions", competitions)
        if counts.get("excluded"):
            st.caption(f"Simulations exclues : {counts['excluded']}")
        st.caption("Les anciens enregistrements sans nom de match affichent leur identifiant. 500 lignes récentes au maximum.")
    selected = st.selectbox("Statut", ["Tous les matchs", *STATUSES.values()])
    if selected != "Tous les matchs":
        rows = [row for row in rows if row["Statut"] == selected]
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun match pour ce filtre.")
