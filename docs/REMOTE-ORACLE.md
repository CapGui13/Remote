# Remote — cible Oracle Cloud Always Free

Décision utilisateur : un seul logiciel Windows sur chaque PC, aucun compte externe sur l'hôte contrôlé, aucun VPN séparé, aucun abonnement. Accès permanent uniquement après autorisation initiale explicite et authentification. La cible OCI remplace le déploiement VPN privé comme architecture utilisateur, mais l'ancienne branche reste utilisable comme référence de test.

## Provisionnement (à faire dans le compte du propriétaire)
- Compte Oracle Cloud Free Tier, sans passage à Pay As You Go. Région d'origine européenne, à choisir selon disponibilité ; les instances Always Free sont limitées à la région d'origine.
- Une instance Ubuntu LTS Always Free Eligible, VM.Standard.A1.Flex, maximum 2 OCPU / 12 Go de RAM, volume de démarrage 50 Go. Alternative VM.Standard.E2.1.Micro AMD, 1 Go de RAM. Vérifier la capacité et les quotas actuels dans la console avant création.
- Une IPv4 publique, vérifier son éligibilité gratuite. Aucun load balancer, service payant ou option de stockage supplémentaire. Vérifier la facture estimée à zéro avant validation.
- Authentification SSH par clé uniquement, accès SSH limité à l'adresse de l'administrateur. Ne pas mettre les clés privées, jetons, OCID ou secrets dans le dépôt. Garder les ports d'application fermés tant que le profil public n'a pas passé la recette de sécurité.
- Conserver sauvegarde chiffrée hors dépôt et procédure de restauration. OCI peut récupérer les instances gratuites inactives ; surveiller l'état et les quotas sans créer de trafic artificiel.

## Blocage technique de publication
Le candidat Windows du run 46135910468 impose des adresses RFC1918/CGNAT et ne peut pas se connecter tel quel à une IPv4 publique OCI. Ne pas supprimer globalement ce garde-fou. Préparer un profil OCI distinct, acceptant uniquement l'endpoint de notre instance explicitement provisionnée, avec ancrage de confiance à sa clé publique vérifiée et sans repli vers des serveurs tiers. Vérifier tous les chemins de connexion, les adresses de relais, la négociation authentifiée et chiffrée, les échecs de clé et le refus des modes non sécurisés. La clé publique du serveur n'est pas un secret ni une autorisation d'accès au poste ; prévoir également un contrôle de l'utilisation du relais et une authentification forte, révocable, propre à chaque appareil. Conserver les protections Windows et les avertissements de session. Ne pas exposer l'infrastructure publiquement avant validation de ces contrôles.
- Tester d'abord le serveur et le client dans un environnement isolé. Le smoke test existant valide uniquement le cycle de vie serveur 1.1.16 sur Linux amd64, pas une session cliente ni ARM. Vérifier l'archive arm64 officielle et son SHA-256, tester sur l'instance avant ouverture réseau.
- Après recette et provisionnement, intégrer le serveur et sa clé publique dans le profil de distribution Remote ; aucun mot de passe permanent ni clé privée intégrée au binaire.
- Tester sur deux PC autorisés, y compris authentification incorrecte, révocation, redémarrage, coupure serveur, changement d'adresse et désinstallation. Aucune fusion ou release avant validation.

## Sources
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- https://www.oracle.com/fr/cloud/free/
- https://rustdesk.com/docs/en/self-host/client-configuration/

État : choix et plan de migration enregistrés. Aucun compte Oracle connecté, aucune instance créée, aucun endpoint configuré, aucun service publié. Aucun changement du code Windows dans ce lot.


## Développement hors compte Oracle
Le module `src/remote_endpoint.rs` contient la future politique de destination et de clé publique épinglées : IPv4 publique numérique unique, ports de rôle fixes (21115, 21116, 21117), aucune adresse de substitution et aucune clé d'amont. Ses six tests unitaires sont sans trafic réseau. Le module n'est pas encore activé dans le routage de production ; aucun endpoint réel ni profil de distribution n'existe. En parallèle, la négociation d'identité côté client Remote refuse désormais les replis vers une session dont l'identité distante ne peut pas être vérifiée ; deux tests Rust ciblés contrôlent le refus et l'acceptation. Le test ne prouve pas encore toutes les protections côté hôte et tous les transports. La CI Windows et la CI de validation fonctionnelle doivent confirmer ces changements avant toute distribution. Le provisionnement, l'intégration complète dans chaque chemin réseau et la recette physique restent nécessaires.


## Lot candidat OCI
Un profil expérimental compilé est préparé : paramètres publics REMOTE_OCI_EXPERIMENTAL=1, REMOTE_OCI_IPV4 et REMOTE_OCI_PUBLIC_KEY. La CI standard ne les définit pas. En cas de profil incomplet, les sélections d'ID et de clé échouent sans repli. La sélection du serveur, de la clé et les points d'entrée relais client/serveur sont raccordés à la politique d'adresse épinglée. Le serveur refuse une session entrante non chiffrée dans ce mode. Ce n'est pas une garantie d'isolation globale : audit des chemins de transport, proxy, WebSocket, signalisation, registration, authentification et contrôle de l'utilisation du relais encore requis. Aucun profil expérimental public ne doit être distribué. Les réglages graphiques et la validation de la configuration réelle restent à finir.

Le script deploy/remote-oci/stage_server.py prépare les binaires officiels Linux amd64 ou arm64v8, épinglés à 1.1.16 et SHA-256 publiés dans la release officielle. Il contrôle l'architecture ELF, refuse doublons et liens et n'extrait que hbbs/hbbr dans un nouveau dossier. Il ne lance rien, n'ouvre aucun port, ne modifie aucun pare-feu, n'utilise aucun compte OCI. La CI teste les deux archives réelles et cinq cas synthétiques. Pas de service systemd actif ni de provisionnement. Une installation effective sera réalisée uniquement après vérification de l'instance et de la recette sécurité.


## Audit réseau — blocage de publication confirmé
La release OSS 1.1.16 est incompatible avec notre exigence d'échange authentifié serveur-premier : le code de handle_listener_inner attend le premier message client ; RegisterPk TCP renvoie NOT_SUPPORT. Son relais avec -k _ compare une clé publique, pas une autorisation secrète par appareil. Sources examinées : https://github.com/rustdesk/rustdesk-server/blob/1.1.16/src/rendezvous_server.rs et https://github.com/rustdesk/rustdesk-server/blob/1.1.16/src/relay_server.rs . Le smoke test observe en plus l'absence de premier octet dans une fenêtre d'une seconde. Cela ne démontre pas à lui seul la sécurité du protocole et un smoke vert n'autorise pas le déploiement.

Le mode expérimental exige désormais l'échange authentifié pour les chemins TCP examinés, refuse le proxy configuré et WebSocket, désactive les sondes NAT/IPv6, les requêtes de disponibilité non authentifiées et les connexions directes principales. Les API HTTP partagées et le changement d'ID historique sont bloqués pour Remote ; le changement d'ID reste indisponible tant qu'une implémentation authentifiée n'existe pas. Pas de garantie d'absence de trafic tiers pour toutes les dépendances : une capture réseau complète de deux machines sera nécessaire. Le code du profil expérimental n'est pas activé dans l'artefact standard. La compatibilité fonctionnelle du profil strict est BLOQUÉE et aucun port OCI ne doit être ouvert.

Étapes de résolution possibles : évaluer un serveur libre compatible avec le protocole strict, ou une couche de transport authentifiée intégrée aux deux clients avec enrôlement initial et identités distinctes ; vérifier la compatibilité serveur réelle et l'autorisation de chaque appareil. Ne pas réintroduire de mode non chiffré ni de clé de relais publique comme seule autorisation. Aucun compte externe supplémentaire sur le PC contrôlé n'est souhaité. Aucune option n'a été choisie ni déployée dans ce lot.
