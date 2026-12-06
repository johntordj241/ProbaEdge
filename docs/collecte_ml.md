# Collecte prospective pour le ML

Ce collecteur local couvre uniquement les **compétitions favorites** du profil, ou les couples compétition:saison explicitement fournis. Il n’ouvre pas d’interface de mise et ne modifie ni le modèle, ni le CSV historique de ProbaEdge. Il n’est pas activé par un déploiement Streamlit.

## Fonctionnement

- Une ligne par identifiant de match : premier instantané enregistré dans les 24 heures avant le coup d’envoi, uniquement si le match est indiqué comme non commencé. Le collecteur refuse d’inventer une ligne quand les données manquent.
- Probabilités domicile, nul, extérieur et buts attendus : même calcul que la page **Prédictions** (classement, Elo, contexte, calibration si disponible), en utilisant les réglages d’intensité du profil. La version distingue le calcul calibré du repli statistique. L’instantané est daté et les probabilités ne sont jamais écrasées. Le Dashboard est une autre vue et ne sert pas de référence.
- Le score final est ajouté lors d’un passage ultérieur pour les matchs terminés à la fin du temps réglementaire (FT), à condition que l’instantané soit antérieur au coup d’envoi de la rencontre réellement disputée. Les matchs reportés restent sans résultat tant qu’ils ne sont pas terminés. Pas d’import rétrospectif.
- Les scores sont conservés dans une base locale séparée. Le CSV d’export contient l’origine, la version de référence, l’horodatage, le résultat et l’identifiant du match. Il ne faut pas le mélanger au journal historique des mises.

## Lancement local

Depuis la racine du dépôt, avec l'environnement Python du projet et sa configuration API-Football existante :

```powershell
# Un seul passage, avec les favoris du profil
py -3.11 -m scripts.collect_ml_matches run --favorites

# Passage automatique toutes les 60 minutes tant que la fenêtre reste ouverte
py -3.11 -m scripts.collect_ml_matches run --favorites --interval-minutes 60

# Autre périmètre : liste explicite sans élargir aux autres compétitions
py -3.11 -m scripts.collect_ml_matches run --competition 61:2026

# Export local des matchs terminés, sans écraser de fichier
py -3.11 -m scripts.collect_ml_matches export evaluation_ml.csv
```

Aucun service n’est installé et rien n’est programmé automatiquement par le dépôt. Pour changer le périmètre du mode continu après modification des favoris, arrêter avec Ctrl+C puis relancer. Le cycle lit le calendrier par compétition et ne demande les classements, détails de match et données contextuelles que pour de nouveaux matchs à enregistrer. L’indicateur de progression à utiliser est `finished` du collecteur, pas le compteur historique du tableau de bord.

## Critère pour la prochaine évaluation

Faire un premier bilan après 100 matchs distincts terminés collectés prospectivement. Vers 200, comparer un modèle candidat et la référence sur les mêmes matchs, regroupés par match et séparés dans le temps. Conserver un lot récent jamais utilisé pour régler le modèle. Mesurer log-loss, Brier et calibration, ainsi que les résultats par compétition lorsque l’effectif le permet. Ne pas remplacer le modèle en l’absence de preuve. Ne pas agréger les anciens instantanés Poisson avec ceux de la page Prédictions sans les identifier séparément. Ce jeu d’évaluation n’est pas conçu pour mesurer des gains financiers.
