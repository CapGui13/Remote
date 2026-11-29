# Remote — V1 Windows x64

## Objectif
Client et hôte de bureau distant Windows 10/11 x64 pour des ordinateurs explicitement autorisés par leur propriétaire. Fork de RustDesk 1.5.3 (base 104ef2a86505ba4988dd7dca040aa92de49ab139). Conserver les notices et respecter l'AGPL. Le dépôt GitHub n'est pas un relais réseau.

## Décisions de départ
- Reprendre Rust + Flutter, plutôt que réécrire capture, réseau, codecs et intégration Windows.
- Construire d'abord la base Windows sans changement de nom des binaires/services, pour isoler les régressions.
- Le workflow `.github/workflows/remote-windows.yml` extrait la compilation x64 amont et produit des artefacts EXE/MSI non signés, avec SHA-256, sans publication de release ni service de signature tiers.
- Le moteur Flutter adapté et les autres dépendances amont devront être audités, épinglés et vérifiés avant une diffusion.
- Ne pas considérer le logiciel comme indépendant des services publics RustDesk tant que le serveur de rendez-vous/relais, les mises à jour et les autres endpoints n'ont pas été explicitement vérifiés et configurés.
- Aucun mot de passe, clé privée ou configuration personnelle dans ce dépôt public.

## Jalons
1. Compilation de référence : EXE + MSI x64, tests Rust et clipboard verts, empreintes et logs conservés.
2. Identité Remote : marque visible, ressources Windows, installateur et chemins/service cohérents, séparation des installations RustDesk existantes ; garder les attributions.
3. Réseau : infrastructure privée choisie et authentifiée, absence de bascule non voulue vers serveurs publics, politique de mise à jour propre.
4. Accès permanent : activation explicite initiale par propriétaire, mot de passe unique fort par hôte, possibilité de révocation, indicateur de session et journaux, limitation des tentatives. Ne jamais rendre la connexion anonyme ni désactiver les protections Windows.
5. Validation Windows réelle sur deux machines autorisées.

## Recette bloquante
| ID | Test | Résultat requis |
|---|---|---|
| T01 | Installation propre Windows 10 et 11 x64 | Installation réussie, aucun conflit RustDesk |
| T02 | Hôte installé sans utilisateur connecté après redémarrage | Service opérationnel et connexion autorisée possible sur écran de connexion |
| T03 | Client sur un autre réseau | Connexion chiffrée, écran, clavier, souris |
| T04 | Accès permanent configuré | Aucun clic d'acceptation local requis ; identifiants invalides refusés |
| T05 | Redémarrage demandé par utilisateur autorisé | Reconnexion après disponibilité de Windows et du réseau |
| T06 | Verrouillage et déconnexion Windows | Reprise conforme, sans contourner l'authentification Windows |
| T07 | Coupure réseau | Reconnexion ou erreur claire, aucun accès non authentifié |
| T08 | Presse-papiers, transfert, plusieurs écrans | Fonctionnels selon permissions |
| T09 | Révocation / changement du secret | Ancien accès refusé |
| T10 | Désinstallation | Service supprimé, accès distant désactivé |
| T11 | Infrastructure et mise à jour | Aucun usage non voulu des services publics amont |
| T12 | Signature et intégrité | Signature vérifiée avant diffusion ; empreintes SHA-256 disponibles |

## État
Branche `remote/windows-v1`. Compilation intégrale et tests CI réussis au jalon e27288208c8ee05c127c393e5951d6e0b50d853e (W4 46267044516, W3 46267044442). Artefact non signé disponible ; aucune recette Windows réelle constatée. T01–T12 ne sont pas déclarés intégralement validés. Pas de release ni de fusion. Le candidat TLS reste limité au laboratoire ; aucune connexion Internet de production activée.
