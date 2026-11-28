# Remote : infrastructure privée (préversion)

Architecture retenue : serveur OSS hbbs/hbbr sur un hôte Linux distinct, accessible uniquement depuis un VPN privé ou réseau local maîtrisé. Le PC hôte et le PC client se connectent au VPN avec leurs propres identités et permissions. Aucun transfert de port sur la box ; aucune publication Internet de ce serveur. Les services tiers publics de RustDesk ne sont pas un relais prévu pour cette configuration. Le client conserve cependant son comportement amont et une absence totale de trafic tiers n'est pas encore validée.

## Préparation
- Choisir une machine Linux toujours disponible, distincte du PC que l'on souhaite redémarrer, et lui attribuer une adresse VPN privée stable. Mettre les deux PC dans le même réseau privé avec des ACL limitées à ces machines.
- Installer Docker Compose ; vérifier l'origine et l'empreinte de l'image officielle rustdesk/rustdesk-server. Ne pas utiliser latest en production.
- Définir dans le shell REMOTE_BIND_IP (adresse IPv4 privée de l'hôte serveur) et REMOTE_SERVER_IMAGE (référence officielle avec digest sha256 vérifié). La configuration ne contient aucune valeur personnelle par défaut.
- Dans deploy/remote-server, exécuter `python3 validate_config.py`, puis `docker compose config`. Le validateur contrôle la forme, pas la sécurité du réseau. Vérifier la présence de l'adresse VPN et les ACL/filtrage Docker : les ports publiés Docker peuvent contourner certains pare-feu hôte. Ne pas poursuivre si le serveur est accessible depuis un réseau non autorisé.
- Créer le dossier data avec des droits restrictifs. Démarrer d'abord hbbs afin qu'il génère la paire de clés, puis démarrer les deux services. Sauvegarder data de manière chiffrée hors dépôt ; ne jamais partager la clé privée id_ed25519. Ne communiquer aux clients que id_ed25519.pub. Les ports utilisés sont TCP 21115, TCP/UDP 21116 et TCP 21117.

## Configuration volontaire des deux PC
Installer la préversion uniquement sur des machines de test autorisées, sans RustDesk déjà installé. Ouvrir Paramètres > Réseau > Serveur ID/Relais. Saisir l'adresse VPN du serveur, le relais sur cette même adresse et port 21117, et la clé publique générée. Laisser l'API vide pour le serveur OSS. Désactiver les vérifications de mise à jour amont si elles restent accessibles. Ne pas autoriser de repli TLS non sécurisé. Pour l'accès permanent, utiliser les réglages de sécurité existants, avec un secret unique fort par hôte, configuré par son propriétaire ; conserver les avertissements de session et le moyen de révoquer l'accès.

## Recette bloquante
- Confirmer que les deux clients s'enregistrent sur le serveur privé, et que la clé incorrecte est refusée.
- Confirmer que la connexion fonctionne depuis un second réseau via le VPN, puis forcer une connexion relayée via les options existantes.
- Couper le serveur : constater l'échec plutôt qu'un basculement non voulu vers un serveur public. Contrôler les destinations réseau, y compris les services annexes de mise à jour. Aucune garantie de fail-closed avant ces vérifications.
- Confirmer l'impossibilité d'accès depuis un appareil non autorisé, et la révocation de l'accès.
- Redémarrer le PC hôte et vérifier le service Windows ainsi que l'authentification Windows normale, sans intervention locale après la configuration initiale.

Références : https://rustdesk.com/docs/en/self-host/rustdesk-server-oss/docker/ ; https://rustdesk.com/docs/en/self-host/client-configuration/ ; https://github.com/rustdesk/rustdesk-server/blob/master/docs/environment-variables.md .

État : fichiers de déploiement et tests de configuration préparés. Aucun serveur n'a été déployé ; aucune adresse, clé ni compte VPN n'a été configuré.

## Profil privé renforcé (candidat suivant)
Remote limite les chemins de connexion ID et d'enregistrement inspectés aux adresses IPv4 privées numériques (RFC1918/CGNAT) et exige une clé publique de serveur distincte de celle d'amont pour ces connexions. Les identifiants avec serveur alternatif, l'accès IP brut, le serveur IP direct, les vérifications de mise à jour amont et l'API de compte sont désactivés dans ce profil. Les adresses de domaine, l'IPv6 et les serveurs Pro ne sont pas pris en charge par ce candidat. La validation de tous les chemins (notamment adresse de relais fournie par le serveur, trafic annexe et reconnexion) reste à réaliser en environnement contrôlé. Ce n'est pas une garantie d'étanchéité réseau ; le VPN et les ACL/pare-feu restent obligatoires.
