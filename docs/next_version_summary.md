# ProbaEdge : état et prochaines étapes

_Mis à jour le 19 décembre 2026. Ce document fait foi pour le candidat `0.1.0-candidate` ; le [rapport généré automatiquement](roadmap.md) est un document historique, pas un relevé de livraison._

| Ordre | Chantier | État vérifié |
|---|---|---|
| 1 | Assainir le dépôt | Fichiers temporaires, environnement Python, données de comptes et deux fichiers de cache retirés de la branche candidate. Historique de l’ancien dépôt non assaini ; aucun partage de vitrine recommandé en l’état. |
| 2 | Vérifier l’installation | Sur un clone neuf Windows / Python 3.11 : dépendances installées, `pip check` sans erreur et 42 tests réussis. La démo et son filtre ont été contrôlés. |
| 3 | Voir et mesurer les simulations | Le journal match par match est dans **Analyse ML** sur la branche candidate. Premier relevé local : 49 prévisions sur 5 compétitions, 4 scores finaux et 45 en attente. Voir le [protocole et le résultat exploratoire](validation-ml.md). La collecte ne réentraîne pas le modèle. |
| 4 | Préparer la vitrine | Démo fictive intégrée, aucun pari réel ; captures d’interface à intégrer. La [version candidate](../CHANGELOG.md) n’a été ni fusionnée ni déployée. Aucune licence déclarée. |

## Conditions avant partage ou publication

- Confirmer que tout identifiant anciennement exposé a été sécurisé. Publier depuis une copie sans historique ancien ou traiter cet historique avec l’accord du propriétaire ; une branche nettoyée ne retire pas les anciennes révisions du dépôt public.
- Ajouter les captures de la vraie interface en mode démo et vérifier qu’aucune donnée de compte ou clé n’y figure.
- Si des résultats de performance sont présentés, les vérifier sur des matchs postérieurs à l’entraînement avec une référence définie à l’avance et publier le volume. Le contrôle sur quatre matchs ne permet aucune conclusion de fiabilité ni de rentabilité.

Les idées des versions futures restent dans l’historique Git de ce fichier ; elles ne sont pas déclarées livrées.
