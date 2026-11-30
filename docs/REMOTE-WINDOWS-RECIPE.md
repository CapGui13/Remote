# Recette Windows — Remote candidat privé

Prérequis : deux machines ou VM de test Windows 10/11 x64 autorisées, réseau VPN privé, serveur hbbs/hbbr configuré, clé publique vérifiée. Ne pas utiliser un ordinateur déjà équipé de RustDesk avant validation des collisions. Faire un snapshot des VM. Les installateurs restent non signés.

| Contrôle | Critère de réussite |
|---|---|
| A1 MSI | Rapport CI : nom Remote, code upgrade distinct, extraction identique au binaire |
| A2 Installation réelle | Programme Remote présent, service Remote conforme, fichiers et registre séparés |
| A3 Réseau non configuré | Pas d'enregistrement/connexion ID sur serveur public, interface indique serveur privé requis |
| A4 Mauvaise clé | Échec de connexion, sans bascule vers public |
| A5 Configuration privée | Les deux appareils s'enregistrent sur le serveur VPN prévu |
| A6 Authentification | Mot de passe fort unique, volontairement configuré par le propriétaire ; refus d'un mot de passe faux |
| A7 Reboot | Redémarrage de l'hôte, contrôle du service, accès distant autorisé puis authentification Windows normale |
| A8 Coupure serveur | Échec propre de la connexion ID ; aucune bascule vers public |
| A9 Révocation | Changement/suppression du secret et révocation des accès ; ancienne autorisation refusée |
| A10 Désinstallation | Service Remote absent, pas de processus résiduel ; vérifier fichiers et règles de pare-feu |
| A11 Flux réseau | Captures côté VM et serveur ; pas de trafic non autorisé (DNS/HTTP/UDP/relay) |
| A12 Cohabitation | Après audit des composants partagés uniquement : installation/désinstallation séparées sur VM jetable |

Enregistrer pour chaque contrôle : version, commit, OS, résultat PASS/FAIL, preuve non sensible (aucun secret ou capture de données personnelles), et anomalie. La CI valide A1 uniquement et les tests unitaires associés. Aucun rapport physique n'a été produit.

## État historique des preuves au premier jalon du 29 novembre 2026

- SHA source : e27288208c8ee05c127c393e5951d6e0b50d853e.
- W4 : https://github.com/CapGui13/Remote/actions/runs/46267044516 (succès, quatre jobs).
- W3 : https://github.com/CapGui13/Remote/actions/runs/46267044442 (succès, six jobs).
- Artefact non signé : https://github.com/CapGui13/Remote/actions/runs/46267044516/artifacts/15313688075. Candidat privé, non distribuable en production.
- A1 : PASS CI au SHA ci-dessus. A2–A12 : NOT RUN en conditions réelles ; aucun test sur les PC de l'utilisateur.

La vérification du stockage de certificats dans une clé HKCU temporaire et du transport TLS loopback ne remplace ni la vérification du service sous LocalSystem, ni le test de session sur réseau réel. Le profil de laboratoire n'autorise aucun accès Internet. Avant tout essai physique, utiliser des VM autorisées, isolées, et contrôler les prérequis, l'authentification, les restrictions de permissions et la possibilité de retrait d'accès. Aucune modification du système de démarrage ni du serveur n'a été effectuée dans cette passe.

## Dossier candidat actuel

Le dossier `qa/acceptance/candidate-record.json` référence le candidat du commit de895fdd61172f6f9538ba9328469b46a84c2c8b, [build 46373865406](https://github.com/CapGui13/Remote/actions/runs/46373865406) (6/6), artefact 15356038866, [audit 46382623683](https://github.com/CapGui13/Remote/actions/runs/46382623683) (2/2), [cohérence 46382952341](https://github.com/CapGui13/Remote/actions/runs/46382952341) (1/1). La fiche actualisée a passé le [run 46420166605](https://github.com/CapGui13/Remote/actions/runs/46420166605). A1 seulement : PASS_CI ; A2–A12 : NOT_RUN. Le [run 46420981263](https://github.com/CapGui13/Remote/actions/runs/46420981263) valide des tests supplémentaires de révocation et refus de trames au laboratoire, pas le candidat Windows en session réelle. Le vérificateur de dossier contrôle la structure et non l'authenticité d'une observation humaine.

## Ordre de recette et portes de décision

| Phase | Contrôles | Condition de passage |
|---|---|---|
| P0 — Préparation | A1 ; VM jetables, snapshots, console indépendante, réseau sans accès extérieur, autorisation explicite, données factices | Vérifier les références du candidat ; ne pas prendre un artefact de staging. Pas de RustDesk existant. L'absence de marqueur dans le diagnostic ne garantit pas l'isolation. |
| P1 — Installation isolée | A2, A3 puis A10 | Autorisation distincte pour tout essai de l'installateur non signé, uniquement en VM dédiée ; aucun accès réel ni exposition publique. Vérifier état avant/après, absence de trafic imprévu, retrait de l'application et de ses accès ; restaurer le snapshot en cas d'échec. |
| P2 — Préconditions de réseau | A4, A5, A8, A11 | Bloquée tant que la compatibilité effective du client et du serveur sur le profil choisi et son autorisation ne sont pas démontrées en laboratoire. Aucun assouplissement de l'authentification ni repli public. |
| P3 — Session autorisée | A6, A7, A9 | Bloquée avant P2 ; valider authentification incorrecte, indicateur de session, refus après révocation et protections Windows inchangées. |
| P4 — Cohabitation | A12 | Bloquée jusqu'à résolution des collisions décrites dans REMOTE-IDENTITY-AUDIT.md. |
| P5 — Distribution | Signature et intégrité, T12 dans REMOTE-V1.md | Bloquée ; aucune release et aucune diffusion sur un ordinateur réel tant que les contrôles requis ne sont pas satisfaits. |

Pour chaque phase : consigner le SHA de l'artefact, la version Windows, le contrôle tenté, le résultat et un identifiant de preuve neutre. Conserver les preuves localement, sans secrets ni données personnelles. Arrêter la recette en cas d'accès inattendu, de trafic hors périmètre, de révocation inefficace ou d'effet sur un autre logiciel. La restauration de snapshot ne constitue pas un PASS de désinstallation. Aucune phase P1–P5 n'a été exécutée ici.

Le profil OCI expérimental reste inactif ; l'ancienne recette VPN n'est pas une validation de cette cible. L'ouverture d'un compte Oracle ne résout pas le blocage de compatibilité. Ne pas provisionner un serveur public pour compenser une preuve manquante.
