# Remote — lot d'intégration nocturne

Compilation de référence réussie : [run 46085213792](https://github.com/CapGui13/Remote/actions/runs/46085213792), EXE/MSI, tests Rust et clipboard verts. Base upstream 1.5.3.

## Lot livré dans cette branche
- Identité visuelle Remote dans l'accueil Windows, mention de préversion et attribution RustDesk.
- Métadonnées Windows descriptives Remote Preview, sans effacer les mentions de copyright.
- Tests widget en clair/sombre et sélection de tests existants de saisie ID et d'approbation des demandes.
- Pipeline x64 séquentiel : génération du pont et composant auxiliaire en parallèle, compilation, tests Flutter et Rust, empaquetage EXE/MSI, empreintes et rapport de provenance, artefact GitHub Actions (dépôt public : ne jamais y mettre des secrets).
- Pas de publication de release et pas de signature externe.

## Suivi des 12 chantiers
| Mission | État de ce lot |
|---|---|
| M1 Identité | Préversion visible ; identité native à isoler |
| M2 Interface | En-tête personnalisé ; simplification globale non réalisée |
| M3 Accès permanent | Fonction amont conservée ; validation sur machines autorisées à faire |
| M4 Service Windows | Service amont conservé ; démarrage à froid à tester |
| M5 Réseau | Infrastructure privée et endpoints à configurer ; aucune indépendance revendiquée |
| M6 Sécurité | Authentification et protections amont conservées ; audit et validation à faire |
| M7 Ergonomie | Tests existants de saisie et demandes ; favoris à valider |
| M8 Performance | Codecs amont ; benchmark réel à faire |
| M9 Installateur | Paquets de préversion ; identité MSI amont conservée |
| M10 Fiabilité | Tests de régression ; reconnexion réelle à valider |
| M11 Tests | Tests de marque ajoutés et sélection de régression intégrée |
| M12 Compilation | Pipeline déclenché par modification du workflow ; résultat à contrôler |

**Pas de cohabitation garantie avec RustDesk** : utiliser des machines de test isolées. Les identifiants service/MSI et les paramètres réseau restent ceux d'amont. Ne pas traiter les binaires non signés comme une release de production. Les protections et avertissements de consentement ne sont pas supprimés. L'accès sans surveillance doit être volontairement configuré par le propriétaire de chaque hôte, avec un secret unique et révocable. Ne pas placer de secrets dans ce dépôt public.

## Recette
Voir [REMOTE-V1.md](REMOTE-V1.md) pour les 12 tests physiques bloquants. Le workflow ne peut pas les simuler ni corriger seul un échec.
