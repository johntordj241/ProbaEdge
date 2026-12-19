# ProbaEdge

ProbaEdge est un tableau de bord Streamlit pour explorer les données de football, produire des probabilités et suivre des **simulations avant match**. Il ne place pas de paris.

## Démarrer avec Python 3.11

Depuis le dossier du dépôt :

```bash
python -m venv .venv
```

Activez l'environnement : `.venv\Scripts\Activate.ps1` sous PowerShell ou `source .venv/bin/activate` sous macOS/Linux. Puis :

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Ouvrez l'adresse locale affichée dans le terminal. Dans **Analyse ML**, sélectionnez **Données de démonstration** pour découvrir le tableau sans clé. Les lignes de démo sont fictives et ne sont jamais enregistrées.

### Activer les données réelles

Copiez `.env.example` vers `.env` et renseignez `API_FOOTBALL_KEY` pour accéder au calendrier et aux résultats. OpenAI (assistant), OpenWeather (météo), Supabase et les canaux de notification sont facultatifs selon les fonctions utilisées. Ne commitez aucun secret.

Pour enregistrer une collecte locale après avoir défini les compétitions favorites :

```bash
python -m scripts.collect_ml_simulations
```

L'historique reste dans un fichier SQLite local ignoré par Git. Une exécution collecte les prévisions disponibles et rapproche les scores reçus ; elle ne réentraîne pas le modèle. La planification est à configurer séparément dans l'environnement de déploiement.

## Contrôles qualité

```bash
python -m pytest -q
```

GitHub Actions exécute les tests sur Python 3.11. Les versions des dépendances directes sont fixées. Les résultats anciens ne constituent ni une validation hors échantillon ni une preuve de rentabilité. Voir [le protocole d’évaluation](docs/validation-ml.md).

## Version et réutilisation

Voir [le journal des changements](CHANGELOG.md). Le dépôt est consultable publiquement ; aucune licence de réutilisation n'est déclarée. Les données externes restent soumises aux conditions de leurs fournisseurs.
