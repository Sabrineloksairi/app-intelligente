# ADR 006 : Déploiement de MaintAI (image publiée, modèle de la CI, retour arrière)

Date : 03/12/2026 · Auteurs : Aya Haffari

## Contexte
Depuis la séance 8, l'image Docker de MaintAI n'existe que sur le PC qui l'a construite. Le chef de projet veut une version en service qui soit une version testée, un modèle qui vienne du même run que l'image, et la possibilité de revenir à la version précédente en une minute. Le PC de déploiement n'a que Docker : ni Python, ni le code source.

## Options étudiées
1. **Copier le dossier du projet sur le PC de déploiement et lancer `docker compose up --build`** : simple, mais il faut tout le code et Docker doit reconstruire l'image sur place (lent, et rien ne garantit que ce soit la version testée par la CI).
2. **Envoyer l'image en fichier (`docker save` puis `docker load`)** : marche sans registre, mais le transfert est manuel, lourd (plus d'un Go sur le disque) et sans historique de versions.
3. **Publier l'image sur un registre (ghcr.io) à chaque tag `v*`, et la télécharger sur le PC de déploiement** : image testée par la CI, versions nommées (v0.5.0, v0.5.1), téléchargement automatique par `docker compose up`. Inconvénient : il faut un compte et un paquet public, et ghcr.io doit être joignable.
4. **Modèle dans l'image ou téléchargé par la CI** : mettre le modèle dans l'image évite de le fournir, mais l'image se mélange alors avec un artefact entraîné ; le modèle peut aussi être pris dans l'artefact `maintai-modele` du run, qui est produit par le même run que l'image.

## Décision
Je publie l'image sur ghcr.io à chaque tag `v*` (job `image`, protégé par `needs: test` et par la condition sur les tags), et le PC de déploiement la télécharge. La version qui tourne est une seule ligne du `.env` (`MAINTAI_IMAGE=ghcr.io/eyahaf2/maintai:<tag>`). Le modèle et les données viennent de l'artefact `maintai-modele` du même run, posés à côté de `compose.yaml` ; la clé API reste dans le `.env` écrit à la main, jamais dans Git ni dans l'image.

**Retour arrière** : on remet l'ancien tag dans `MAINTAI_IMAGE`, puis `docker compose up -d`. Mesuré : environ 19 s (l'ancienne image est encore sur le PC, rien à télécharger), contre 290 s pour la première mise à jour de v0.5.0 vers v0.5.1 (téléchargement de l'image).

## Conséquences
Facilite : des versions testées et nommées, une mise à jour et un retour arrière en une ligne, un PC de déploiement sans Python ni code. Rend plus difficile : le paquet ghcr.io doit être public (ou le PC doit se connecter), le premier téléchargement dépend du réseau, et le modèle doit rester compatible avec l'image (mêmes versions de bibliothèques). À surveiller : la dérive des données (`python -m maintai.drift`), car aucune de ces garanties ne dit que le modèle reste bon sur de nouveaux relevés ; et le fait que le journal des prédictions (`logs/`) n'est pas versionné.
