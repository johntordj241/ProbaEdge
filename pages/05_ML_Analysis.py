"""Page Streamlit pour analyse complète du modèle ML"""

import streamlit as st
from utils.ml_simulation_ui import show_simulation_journal
from utils.ml_prediction_engine import MODEL_STATS


st.set_page_config(
    page_title="Analyse ML",
    layout="wide",
    page_icon="🤖",
)

st.title("Analyse ML")

st.caption(
    "Suivez les prévisions enregistrées avant match et comparez-les aux scores finaux."
)

show_simulation_journal(st)

# Les mesures anciennes concernent un autre modèle, pas le journal courant.
with st.expander("Archives du modèle v2 : chiffres historiques non validés sur le journal"):
    st.warning(
        "Une partie des données se chevauchait entre entraînement et test. "
        "Ces chiffres ne mesurent pas la fiabilité sur de nouveaux matchs "
        "ni la rentabilité. Ils ne constituent pas une recommandation de pari."
    )
    columns = st.columns(3)
    columns[0].metric("ROC-AUC historique", f"{MODEL_STATS['roc_auc']*100:.1f}%")
    columns[1].metric("Exactitude historique", f"{MODEL_STATS['accuracy']*100:.1f}%")
    columns[2].metric("Taux de réussite historique", f"{MODEL_STATS['win_rate']*100:.1f}%")
