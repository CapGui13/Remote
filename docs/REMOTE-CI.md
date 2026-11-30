# Remote — circuits CI rapides et intégration complète

## Quatre circuits indépendants

| Circuit | Déclenchement | Couverture |
|---|---|---|
| W1 Windows rapide | modifications ACL/DPAPI/endpoint, manifests, harness | compilation et tests des fichiers ACL, identité DPAPI, validation des certificats et stockage candidat réels sur Windows ; cycle de vie dans une clé HKCU temporaire, sans service ni moteur |
| W2 Flutter rapide | modifications Flutter/traductions/harness | quatre suites de tests réelles (marque, configuration/favoris, reconnexion, formatage ID) dans un paquet temporaire sans bridge natif |
| W3 Fonctionnel | modifications réseau/serveur/transport/QA | TLS, politiques, serveur isolé, diagnostics Windows, staging Oracle, compose privé |
| W4 Windows complet | modification du workflow, manifests/overlays C++, MSI ou scripts de packaging, ou demande de jalon | intégration Rust/Flutter, bridge, tests complets existants, FramedStream, EXE/MSI et audit |

Les circuits sont des workflows indépendants : GitHub les exécute en parallèle dans la limite de ses runners. W4 ne se relance plus pour chaque fichier src/ ou flutter/. Aucun test complet n'est supprimé de W4. Un succès W1/W2/W3 n'est pas une validation complète du binaire.

## Demander un jalon W4

Sur la branche remote/windows-v1, ajouter un nouveau texte daté dans qa/remote/full-build-request.txt et pousser le commit. Le changement de ce fichier déclenche W4 sur le SHA exact du commit, même si le workflow n'existe pas sur la branche par défaut. Le déclenchement manuel workflow_dispatch reste disponible lorsque GitHub le permet. Avant tout artefact destiné aux essais, vérifier que les validations correspondent au SHA source ou à un commit de jalon contenant exactement les mêmes sources. Aucun déploiement ni publication automatique.

## Cache C++

Le cache fichier vcpkg stocke les archives de paquets compilés dans un répertoire temporaire, restaure une clé spécifique au manifeste, aux overlays, au triplet et à la version vcpkg, puis sauvegarde dès la réussite de la construction des dépendances, avant les tests/packaging. vcpkg contrôle l'ABI des paquets. Si le service de cache échoue, les dépendances sont reconstruites ; les tests ne sont pas ignorés. Une première exécution sans cache ne démontre aucun gain. Les résultats doivent être mesurés sur au moins deux exécutions comparables.

## Limites

W1 teste le stockage candidat en contexte utilisateur ordinaire, mais pas les ACL du chemin de production, le vrai appel platform de RustDesk, ni LocalSystem après redémarrage. W2 ne compile pas la page complète ni le menu d'approbation, qui restent testés dans W4. W3 ne teste pas une session de contrôle à distance réelle. Aucune régression ne doit être masquée pour gagner du temps.

## Diagnostic d'installation et validation du candidat

Le diagnostic local distingue l'absence de traces d'installation, les traces incohérentes et les cas nécessitant une revue de cohabitation RustDesk. La présence d'un fichier et d'un service ne prouve ni le bon fonctionnement ni une autorisation de session. Les huit combinaisons sont testées sur des données synthétiques ; le runner Windows propre vérifie l'absence de prétention à un essai réel.

W4 parallèle validé : run 46322871608 (6/6), artefact candidat 15335791593 ; audit indépendant 46326006195 (2/2), cohérence des preuves 46326122720 (1/1). Les deux voies sont obligatoires avant la validation CI du paquet. Le benchmark avec cache (46320379672) a duré 23 min 13 s contre 29 min 49 s pour la compilation classique 46291372736, mesurés du premier au dernier job. Les temps peuvent varier. Candidat non signé ; aucun essai réel ni approbation de production.
