# RSS Stade Rochelais (non officiel)

Flux RSS 2.0 des actualités du site officiel. Titre, lien, date de publication, résumé disponible et photo originale lorsqu'une URL est trouvée (Media RSS et enclosure lorsque le type MIME est identifiable). Déduplication par URL. Conservation de 100 articles maximum, du plus récent au plus ancien.

## Installation GitHub
1. Créer un dépôt public `rss-stade-rochelais` (branche `main`). Décompresser le ZIP et ajouter tous les fichiers, y compris `.github/workflows/rss.yml`. Vérifier que ce chemin existe dans le dépôt.
2. Settings → Pages → Build and deployment → Source : **GitHub Actions**. Settings → Actions → General : autoriser les workflows nécessaires et, si nécessaire, Read and write permissions.
3. Actions → Actualiser le RSS Stade Rochelais → Run workflow → main. Vérifier le succès des étapes et le nombre de photos dans le journal de `python generate.py`.
4. Le lien du flux sera `https://VOTRE-PSEUDO.github.io/rss-stade-rochelais/feed.xml` (remplacer VOTRE-PSEUDO). Le lien n'existe qu'après le premier déploiement réussi.
5. Actualisation programmée toutes les 15 minutes (GitHub peut retarder les exécutions). Pour une fréquence de 5 minutes, modifier le cron ou utiliser votre déclencheur externe existant avec un jeton limité à ce nouveau dépôt. Ne jamais mettre le jeton dans le dépôt.

Les dates officielles sans heure sont représentées à minuit, heure de Paris ; une heure réelle est utilisée si elle est disponible dans les métadonnées. Une photo manquante n'empêche pas la publication. Les lecteurs RSS n'affichent pas tous les images de la même façon. Si le site bloque les requêtes ou modifie son HTML, le workflow peut échouer et conserve alors le dernier flux publié. Le téléchargement direct du HTML du site n'a pas été possible dans l'environnement de création ; les tests locaux couvrent un HTML simulé, pas le site réel. Vérifier le premier lancement avant de considérer le flux opérationnel. Les images restent hébergées sur le site source ; respecter les droits de réutilisation.
