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


## 30 novembre 2026 — M20/M21 : récupération et critères d'arrêt

Référence vérifiée : branche au SHA 32bd202f8c5ea3ca64667c46593fe660fa4e2cee. Les runs [dossier de recette](https://github.com/CapGui13/Remote/actions/runs/46326590355), [fonctionnel](https://github.com/CapGui13/Remote/actions/runs/46326388957), [cohérence](https://github.com/CapGui13/Remote/actions/runs/46326122720), [audit](https://github.com/CapGui13/Remote/actions/runs/46326006195) et [candidat](https://github.com/CapGui13/Remote/actions/runs/46322871608) sont terminés avec succès. Aucun build en cours parmi ces runs.

### Procédure de récupération à valider sur VM jetable (non exécutée)

| Incident observé | Action de confinement et critère de reprise |
|---|---|
| Empreinte du paquet différente du manifeste | Ne pas exécuter le paquet ; conserver uniquement les références non sensibles et reprendre avec un artefact vérifié. |
| Installation incomplète ou conflit avec RustDesk | Isoler la VM, conserver le diagnostic local sans secrets, restaurer le snapshot initial ; ne pas supprimer manuellement des composants partagés. |
| Connexion inattendue ou révocation inefficace | Déconnecter le réseau de test, interrompre les essais, retirer les autorisations de test ; aucune reprise avant analyse et validation du refus d'accès. |
| Identité ou certificat compromis | Considérer les identités de test concernées comme invalides ; ne pas réutiliser leurs secrets ni restaurer une autorisation révoquée depuis une sauvegarde. |
| Échec de désinstallation | Garder la VM isolée, relever les écarts sans données personnelles et restaurer le snapshot ; ne pas déclarer A10 réussi. |

Prévoir un snapshot propre avant toute installation, une console locale indépendante du logiciel, et un réseau isolé sans données personnelles. Le retour au snapshot ne prouve pas une désinstallation réussie. Les preuves A2–A12 restent NOT RUN. Cette passe documentaire ne modifie aucun binaire ni mécanisme d'accès et ne nécessite pas de compilation. M20/M21 restent partiels. M15/M16 : incompatibilité du profil OCI strict avec le serveur OSS et absence de validation de bout en bout ; aucune activation. Prochaine passe : revue défensive des critères de refus et des limites du laboratoire, sans exposition réseau.

## 30 novembre 2026 — M21/M22 : cohérence défensive du dossier

Base vérifiée : 5d107237611aab9488a49dabb0a4938ac3dfade0. Les cinq runs référencés ci-dessus sont toujours terminés avec succès. Revue du validateur hors ligne : il acceptait un préfixe CI vide ou des références étrangères au candidat, ainsi qu'un booléen comme numéro de schéma. Correction de ces cas et refus de preuves attachées à un contrôle BLOCKED. Quatre tests synthétiques supplémentaires ; validation CI à constater. Aucun changement de binaire, de transport ou d'accès. Le validateur reste structurel et ne garantit pas l'authenticité des preuves. A2–A12 restent NOT RUN. Prochain chantier : constater le résultat de la CI et conserver les limites de recette ; compatibilité OCI toujours bloquante.

## 30 novembre 2026 — bilan de clôture nocturne

HEAD contrôlé : c6c48371e1c435d2e36616b0d3e2e1d392428156. Les jobs des cinq runs liés ci-dessus ont été relus et sont tous terminés avec succès (13 jobs au total). Ces runs historiques ne prouvent pas la validation des quatre nouveaux tests. La recherche des workflows associés au commit via le connecteur, limitée aux déclenchements PR, ne retourne aucun run ; aucune conclusion globale sur les autres déclenchements. Aucun build supplémentaire lancé. A2–A12 restent NOT RUN. M15–M22 ne sont pas déclarées terminées. Priorité suivante : obtenir une preuve CI spécifique au validateur modifié, puis vérifier les refus d'accès et la révocation en laboratoire autorisé et isolé. Aucun déploiement ni modification des mécanismes d'accès.

## 30 novembre 2026 — validation locale des corrections nocturnes

Commit CI e129f4af64ea499af4c84b8e98766c244161b1e2 : le rapport de recette enregistre désormais le SHA du validateur, le numéro du run et les empreintes des trois entrées. Aucun nouveau run GitHub constaté au moment du contrôle ; ne pas assimiler cette modification à une CI réussie. Exécution locale hors ligne de `python -m unittest discover -v` sur les trois fichiers reconstitués à l'identique, dont les SHA Git vérifiés sont f05c8e231e77448791a2fff36adc22954992c021 (validateur), bb99fce639591946ff0a012a014b14cb1120ba8b (tests), 739384c7b026385a5ab55db8aeac0dfbde7357b8 (dossier). Résultat : 11/11 réussis, dont les quatre tests nocturnes. Rapport : 1 PASS_CI historique, 0 PASS_VM, 11 restants. Aucune modification du binaire, installation ou connexion. La CI spécifique au nouveau commit et le blocage de compatibilité serveur restent ouverts ; prochaine priorité : revue de l'isolation des composants et des erreurs utilisateur, sans activation de transport public.

## 30 novembre 2026 — M17/M18 : messages de refus réseau

Base vérifiée bfc80048d955c549a4ab010bb11243af4cc8b0bd ; derniers runs visibles 46326590355, 46326388957, 46326122720, 46326006195, 46322871608 terminés avec succès, pas de nouveau run de recette constaté. Huit clés d'erreurs existantes vérifiées dans src/client.rs et ajoutées sans doublon aux tables FR/EN et au modèle de traduction. La boîte de dialogue Flutter utilise déjà translate(text). Les messages expliquent la configuration privée, l'identité non vérifiée ou la politique de relais ; ne conseillent jamais de contourner un refus. Les chaînes canoniques, l'authentification, les critères de reconnexion et le transport ne sont pas modifiés. Un test Rust de présence des traductions et un jalon W4 sont ajoutés ; validation CI à constater. M15 demeure bloquée : cette amélioration n'établit pas l'interopérabilité OCI et ne permet aucune activation publique. Prochaine priorité : constater W4/W2 puis continuer l'audit d'isolation Windows.

## 30 novembre 2026 — M19 : empreintes de cohabitation Windows

Base ba8fb575572ca33008c4f82b6b717bb449cbea2a. Derniers workflows visibles toujours verts, mais aucune CI au SHA du lot M17/M18 constatée. Revue des actions MSI et des pilotes : confirmation statique de ressources partagées (broker, pilote d'écran, pilote d'impression). Extension du diagnostic read-only pour reconnaître le fichier et les marqueurs de registre conventionnels de RustDesk, en complément du service ; huit cas synthétiques ajoutés et contrôle de non-approbation de cohabitation dans W3. Voir REMOTE-IDENTITY-AUDIT.md. Aucun mécanisme d'accès, action d'installation, service ou pilote modifié. Pas de garantie pour les installations portables/personnalisées. W3 demandé par ce lot ; aucun test Windows exécuté localement (PowerShell non disponible). M19 partielle ; la cohabitation reste interdite jusqu'à preuve de séparation. Prochaine priorité : obtenir les runs W2/W3/W4 manquants et résoudre les éventuels échecs réels.

## 30 novembre 2026 — reprise CI

Le dernier run visible était 46326590355, au SHA 32bd202f8c5ea3ca64667c46593fe660fa4e2cee. La capture de l'onglet Actions indiquait que GitHub avait désactivé les workflows du fork ; l'utilisateur confirme les avoir réactivés. Ce lot demande W4, W3 et la recette sur un même nouveau SHA, à partir de 967196aa2a4ce308e412336a9b8832710e3dd075, sans changer le logiciel ni la logique des workflows. Résultats à constater ; aucun déploiement, fusion ni release.

## 30 novembre 2026 — CI rétablie et nouveau candidat

SHA de895fdd61172f6f9538ba9328469b46a84c2c8b : [W4 46373865406](https://github.com/CapGui13/Remote/actions/runs/46373865406) 6/6, [W3 46373865417](https://github.com/CapGui13/Remote/actions/runs/46373865417) 6/6, [recette 46373865502](https://github.com/CapGui13/Remote/actions/runs/46373865502) 1/1 : tous les jobs terminés avec succès. Artefact final non signé 15356038866, digest GitHub sha256:f85561efe714c3587ad2a255584d3cf6b3ab16b5e3633aa28f52e42e00c3e5d5. L'audit indépendant est repointé sur ce nouveau candidat exact ; résultat à constater avant de repointer le contrôle de cohérence. L'ancienne fiche de recette reste liée à l'ancien candidat en attendant cette chaîne de preuves. Aucune installation ni session réelle démontrée ; compatibilité serveur stricte et cohabitation Windows toujours non validées. Aucun nouveau build complet demandé.

## 30 novembre 2026 — audit indépendant du candidat renouvelé

[Run 46382623683](https://github.com/CapGui13/Remote/actions/runs/46382623683) : 2/2 jobs réussis. Audit MSI en lecture seule et inventaire des dépendances terminés pour le candidat non signé du run 46373865406 (SHA de895fdd61172f6f9538ba9328469b46a84c2c8b). Rapports disponibles : 15358519150 (MSI) et 15358753746 (inventaire). Le contrôle de cohérence est repointé vers ces références exactes et demandé ; résultat à constater. Pas d'exécution des installateurs, pas de nouveau build complet ni d'approbation de mise en production.

## 30 novembre 2026 — chaîne de preuves du nouveau candidat

[Contrôle 46382952341](https://github.com/CapGui13/Remote/actions/runs/46382952341) : 1/1 réussi, rapport 15359426165 disponible. Les 16 jobs des cinq runs (W4 6, W3 6, recette 1, audit 2, cohérence 1) sont verts ; la recette initiale validait encore la fiche historique. La fiche de recette est désormais repointée sur le candidat de895fdd61172f6f9538ba9328469b46a84c2c8b, artefact 15356038866, et sa chaîne de preuves vérifiée. A1 reste PASS_CI ; A2 à A12 restent NOT_RUN, aucune preuve VM reportée ni approbation de production. Une validation structurelle de la fiche actualisée est demandée. Aucun changement de binaire, de transport, d'autorisation ou d'installation. Compatibilité serveur stricte, signature, cohabitation et recette réelle toujours ouvertes.

## 30 novembre 2026 — M16 : refus et révocation en laboratoire

La fiche actualisée a passé [le run 46420166605](https://github.com/CapGui13/Remote/actions/runs/46420166605), SHA af306db366b59d2f9a694d2b9fba88377cb9e5e0. Deux tests défensifs ajoutés au gateway loopback de laboratoire : révocation simultanée de deux flux du même appareil tout en laissant intact le flux d'une autre identité autorisée, et fermeture de flux UDP présentant des longueurs invalides (zéro ou au-delà du maximum). Uniquement des certificats et des données d'écho synthétiques ; pas de session bureau, aucun changement de transport ou de politique d'accès. W3 demandé, résultat à constater. M15 reste bloquée sur l'intégration client Windows/serveur ; aucune activation de profil OCI ni approbation de production.

## 30 novembre 2026 — fin de la passe M16 et préparation de recette

[Run 46420981263](https://github.com/CapGui13/Remote/actions/runs/46420981263) terminé avec succès au SHA 72cfdee11fb6acec315a60a4b9961f176bdd8c6d ; les nouveaux tests défensifs du laboratoire sont validés en CI. Actualisation de REMOTE-WINDOWS-RECIPE.md : références exactes du candidat, ordre des phases, critères d'arrêt et blocages distincts (compatibilité réseau, cohabitation, signature). Aucun changement de code ni nouvelle compilation demandée. La prochaine étape concrète exige un environnement VM Windows jetable autorisé et isolé ; aucune installation ni session réelle effectuée ici. A2–A12 restent NOT_RUN. Aucun compte Oracle requis pour P0/P1.
