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

Le dossier `qa/acceptance/candidate-record.json` référence le candidat du commit 848f30d7, build 46322871608 (6/6), artefact 15335791593, audit 46326006195 (2/2), cohérence 46326122720 (1/1). A1 seulement : PASS_CI ; A2–A12 : NOT_RUN. Le diagnostic plus récent (46326388957, 6/6) ne constitue pas une preuve d'installation. Le vérificateur de dossier contrôle la structure et refuse une validation physique fondée uniquement sur la CI ; il ne vérifie pas l'authenticité d'une observation humaine. Conserver les preuves non sensibles localement, sur des VM isolées et autorisées, et référencer uniquement des identifiants neutres. Aucun secret ni donnée personnelle dans le dépôt. Le serveur réel, les essais physiques et la signature restent bloquants. Aucun dossier de production approuvé.
