# Remote — validation fonctionnelle et passage aux deux PC

Le candidat Windows privé du run [46135910468](https://github.com/CapGui13/Remote/actions/runs/46135910468) a passé compilation, tests Rust/Flutter et extraction MSI. Ce lot ne change pas le binaire et ne déclenche pas une nouvelle compilation Windows.

## Validation du serveur
Le workflow Remote - functional server validation récupère uniquement l'archive Linux amd64 officielle RustDesk Server OSS 1.1.16 et contrôle son empreinte SHA-256 publiée par GitHub Releases. Il lance les deux processus sans privilèges root dans un espace réseau Linux jetable dépourvu de route externe. Il vérifie la génération des clés, les ports TCP/UDP, l'arrêt et le redémarrage, la conservation de la clé publique et le nettoyage. Les clés et logs bruts restent temporaires ; seul un rapport de résultats est publié.

Ce test ne démontre ni l'authentification d'un client, ni une session relayée, ni le fonctionnement réel d'un VPN. Le déploiement Docker de production reste distinct et nécessite un digest d'image vérifié, un hôte privé autorisé et des ACL appropriées.

## Diagnostic Windows non intrusif
Sur chaque PC de test, télécharger le script qa/remote/Test-RemoteReadiness.ps1 depuis cette branche. L'examiner, puis l'exécuter dans PowerShell selon la politique de scripts de la machine. Aucun changement de service, aucun mot de passe, aucune lecture de configuration de connexion. Il vérifie la présence de l'application et du service Remote et détecte un service RustDesk existant. Facultativement, après déploiement, passer -ServerIPv4 suivi de l'adresse privée connue du serveur ; seuls les trois ports TCP de ce serveur sont testés. Ne pas envoyer de mot de passe, clé privée ou capture de bureau. Un rapport sans nom de machine ni adresse IP peut être sauvegardé avec -ReportPath.

## Ce qu'il manque pour un essai réel
1. Choisir un hôte serveur toujours joignable, séparé du PC à contrôler, et un réseau privé reliant les deux PC.
2. Déployer le serveur avec la procédure REMOTE-PRIVATE-NETWORK.md, vérifier les ACL et ne partager que la clé publique.
3. Installer le candidat sur des machines autorisées sans RustDesk préexistant ; configurer manuellement le serveur et sa clé, avec la méthode d'authentification sécurisée existante.
4. Suivre la recette REMOTE-WINDOWS-RECIPE.md, en particulier le redémarrage, l'accès sans intervention locale après consentement initial, le refus d'un accès incorrect et la révocation.

**Aucun serveur de production ni ordinateur personnel n'a été modifié.** Ne pas confondre le test de démarrage isolé avec une validation de prise de contrôle.
