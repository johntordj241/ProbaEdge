# Validation des prévisions

Le journal collecte les probabilités émises avant le coup d’envoi. Le rapprochement avec le score final ne change pas la prévision d’origine et ne déclenche pas de réentraînement.

## Protocole avant publication de métriques

1. Figer les dates d’entraînement et de validation. Dédupliquer par identifiant de match ; aucune rencontre de validation ne doit être présente côté entraînement.
2. Sur les matchs suivants, ne retenir que les scores finaux réglementaires liés à une prévision horodatée avant le coup d’envoi.
3. Par version de modèle, comparer la précision 1N2 et le score de Brier à une référence fixée avant le test (par exemple, la distribution 1N2 du jeu d’entraînement). Ne pas choisir la référence sur les scores de validation.
4. Publier les dates, les volumes, la couverture par compétition et les incertitudes. Un bon taux de réussite ne suffit pas à démontrer la rentabilité.

La démo d’interface est fictive, exclue de toute évaluation. Aucun résultat de validation sur le nouveau journal n'est revendiqué ici.
