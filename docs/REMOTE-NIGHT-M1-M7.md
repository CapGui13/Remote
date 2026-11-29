# Remote — chantier nocturne M1 à M7 (29 novembre 2026)

Base vérifiée : 169ae8342e569e58afccd41c0619c6379d3f9712. CI fonctionnelle 46195671634 et Windows 46195671601 réussies. Le transport TLS est encore un prototype loopback ; ne pas assimiler les tests de laboratoire à une session bureau réelle.

Objectif : un seul programme Windows sur chaque PC autorisé, configuration initiale explicite, accès ultérieur authentifié sans intervention locale. Oracle envisagé mais non provisionné.

| Mission | Critères | État au départ |
|---|---|---|
| M1 | Enrôlement explicite d'appareils autorisés, identité unique et liaison certificat/ID, gestion des erreurs et absence de doublons ; pas d'inscription anonyme. | À faire |
| M2 | Identité du service Windows : vérifier jeton effectif et droits de stockage, séparation utilisateur/service, tests du stockage et de la révocation. Indiquer les tests LocalSystem/redémarrage restant à faire. Ne pas modifier de machine réelle. | À faire |
| M3 | Éprouver en laboratoire le transport natif avec les interfaces de session du moteur ; conserver authentification du pair et de la session, contrôle d'accès, chiffrement et protections Windows. Aucun repli silencieux. Ne pas activer un chemin OCI public avant validation complète. | À faire |
| M4 | Cycle de vie des certificats : autorisation explicite, expiration, renouvellement, révocation durable ; tests positifs et négatifs avec identités fictives. | À faire |
| M5 | Interface de configuration initiale claire : état, erreurs, action explicite, réinitialisation/révocation ; pas de secret dans les logs. | À faire |
| M6 | Revoir installateur/désinstallation, préservation de l'identité et retrait explicite, tests de packaging sans modifier une machine réelle. | À faire |
| M7 | Audit et durcissement du candidat serveur : isolation administration, quotas, délais, contrôle des destinations, liaison identité/autorisation, absence de secrets et de ports publics ; tests isolés. Pas de déploiement. | À faire |

## Méthode
Reprendre les commits et résultats CI à chaque passage. Regrouper les lots cohérents pour éviter des compilations redondantes. Commits atomiques avec vérification du SHA parent. Conserver les tests négatifs et signaler les erreurs réelles ; aucun test masqué ni déclaration de réussite sans preuve. Actualiser ce document à chaque passage (commit, fichiers, tests, état M1–M7, prochains travaux et blocages). Ne pas fusionner vers master, ne pas publier de release, ne pas acheter/provisionner Oracle, ne pas exposer de service public. Toute intégration non validée reste désactivée. Ne pas modifier les réglages de démarrage ou les protections de machines réelles. Si une mission est bloquée, avancer sur les tâches indépendantes. Les tests de laboratoire emploient des identités et données fictives, jamais de véritables sessions ou données d'un tiers. Ne pas attendre de micro-validation.

## Journal
- Initialisation : base et CI vérifiées. M1–M7 non validées. Les issues GitHub sont désactivées ; ce document tient lieu de suivi.

- Passe manuelle regroupée (base 10fc4a0) : code candidat M1/M4, registre d'autorisation de laboratoire explicite et persistant, renouvellement, expiration, révocation, refus doublons et fichiers non privés ; test de persistance sur serveur réel isolé. M2 : contrôle supplémentaire du jeton de thread et test d'impersonation, sans changement du service. M5 : état de préversion explicite dans le guide utilisateur. M6 : contrôle MSI du service ciblé par la désinstallation ; aucune désinstallation réelle. M7 : quota par appareil, TLS 1.3 uniquement, tickets désactivés et contrôle d'autorisation périodique des connexions de laboratoire. M3 : toujours prototype, pas de session bureau réelle ni de raccordement actif. Les nouvelles validations CI restent à constater.
- Limites : ledger single-writer hors production, pas d'émission de certificat, pas d'enrôlement automatique, pas de provisionnement. Stockage service avec ACL, recette LocalSystem, autorisation des associations de relais et raccordement au moteur restent indispensables. Aucune mission déclarée intégralement validée.

- Deuxième lot indépendant pendant compilation Windows : M3/M7 — client natif Rust exerce les deux côtés du relais réel sur des données inertes, avec deux certificats et une paire de test explicitement autorisée ; rejet d'un troisième appareil pourtant enrôlé. Les seuls échanges TCP de ce laboratoire sont un TestNatRequest et les paires synthétiques préautorisées ; ce n'est pas un protocole de session de bureau ni un proxy de production. Nouveau test CI fonctionnel requis. Ce lot ne modifie aucun fichier du binaire Windows et ne relance donc pas sa compilation.

- Reprise manuelle du matin : les CI 46202732877, 46202732951 et 46202837269 sont toutes réussies. Les reprises automatiques n'ont pas livré d'autre code. Lot M1/M4 : validation réelle du certificat client par WebPKI (CA, usage client, période de validité) et correspondance de la clé avant toute sauvegarde ou chargement du bundle candidat ; refus des tailles excessives. Le test natif isolé vérifie aussi mauvais émetteur, mauvaise clé, certificat serveur, expiration et taille. Le test registre sépare le format DPAPI des identités valides. Lot M5 : écran de configuration initiale en français/anglais, accès explicite aux onglets existants si autorisés, aucune écriture de paramètres et aucune fausse indication de validation. Tests Flutter ajoutés. M2/M3/M6/M7 : pas de changement de périmètre ni activation publique. Reste à valider le nouveau CI et à concevoir l'émission autorisée, les ACL service et l'intégration complète. Aucun compte Oracle, déploiement ou fusion.

## Rapport final
Pour M1–M7 distinguer CODE / TESTS PASSÉS / RESTE À VALIDER / BLOQUÉ, donner liens des runs, SHA, artefact s'il existe. Les tests réels M8–M12 ne sont pas déclarés faits. Finir par M1–M7 DÉFINITIVEMENT VALIDÉES : OUI/NON.
