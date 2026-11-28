# Remote — candidat identité Windows et réseau privé

Base : compilation du 28/11/2026 réussie, run 46092209387. Ce lot vise une identité primaire Windows Remote (APP_NAME initialisé avant les lectures usuelles de configuration, EXE embarqué, MSI, chemins et service dérivés), sans modifier les mécanismes d'authentification de l'amont. Les GUID de composants MSI Remote sont déterministes, et la licence d'origine est préservée. La branche de compilation produit un candidat non signé, pas une release.

## Points non isolés à auditer avant cohabitation
- RuntimeBroker_rustdesk.exe / WindowInjection.dll (privacy mode) et classes de fenêtres natives.
- Pilotes d'écran et d'imprimante et leur désinstallation.
- Staging des clients personnalisés et identifiants IPC ou chemins codés en dur.
- Effets de is_custom_client() sur le comportement de l'interface et de la mise à jour.
- Absence de repli vers des endpoints publics en cas de panne du serveur privé.

Ne pas installer sur un PC comportant déjà RustDesk. Tests nécessaires : installation et désinstallation en VM Windows 10/11, contrôle du service et des chemins, puis cohabitation uniquement après résolution des collisions. Le service distant conserve l'activation initiale explicite et l'authentification amont ; aucun mot de passe par défaut, aucune suppression des avertissements de sécurité.

Le réseau privé est préparé sous deploy/remote-server et documenté dans REMOTE-PRIVATE-NETWORK.md. Il n'est pas déployé. La vérification Compose ne teste ni un vrai serveur ni les flux réseau. Aucun accès sans surveillance réel n'a encore été démontré.

## Recette MSI automatisée (candidat suivant)
Le pipeline contrôle ProductName, UpgradeCode, la métadonnée de service, le nom de l'exécutable et réalise une extraction administrative du MSI. Il compare le SHA-256 de Remote.exe extrait avec le binaire compilé. Aucun service n'est démarré par cette recette ; le vrai cycle installation/démarrage/redémarrage/désinstallation reste à réaliser en VM dédiée, hors CI hébergée. Les rapports MSI-AUDIT.json et MSI-ADMIN-EXTRACT.log sont joints à l'artefact en cas de succès.
