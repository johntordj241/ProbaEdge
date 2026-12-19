# ProbaEdge

ProbaEdge est un tableau de bord Streamlit pour explorer les données de football, produire des probabilités et suivre des **simulations avant match**. Il ne place pas de paris.

## État de la version candidate · 19 décembre 2026

1. **Dépôt :** la copie de travail de cette branche a été nettoyée. La branche principale et l’historique public n’ont pas été nettoyés dans cette intervention. Ne pas utiliser le dépôt comme vitrine avant d’avoir traité l’historique.
2. **Installation :** vérifiée depuis un clone neuf sous Windows avec Python 3.11. Le contrôle des dépendances et les **42 tests** passent. L’affichage de la démo et son filtre ont aussi été vérifiés.
3. **Simulations :** dans **Analyse ML**, cette version permet de consulter les prévisions enregistrées avant le coup d’envoi, leur statut et le score final lorsqu’il est disponible. La démo utilise des données fictives. Le [premier contrôle du journal local](docs/validation-ml.md#premier-contrôle-du-journal-local) vérifie le calcul, pas la fiabilité du modèle.
4. **Vitrine :** version `0.1.0-candidate` documentée et démo disponible sur cette branche. Les deux captures d’interface restent à ajouter au dépôt. Aucune licence déclarée, aucune version GitHub publiée.

Le [suivi détaillé du candidat](docs/next_version_summary.md) liste les conditions restantes avant partage.

Ces changements sont sur la branche de revue. Ils ne sont ni fusionnés dans `main`, ni déployés sur l’application hébergée.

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
