# Rapport – LivrAI : prédiction de retard de livraison

Groupe : Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais, Abderrahmane Elfarouki · Sujet 7 · Version : 1.0.0
Mesures du 23/12/2026, modèle entraîné à 19 h 56 (UTC)

## 1. Résumé

LivrAI estime, avant l'expédition, le risque de retard de chaque commande et propose une action au planificateur. L'application complète fonctionne : modèle, API sécurisée, interface, tests, Docker et intégration continue.

Le modèle fait mieux que la règle par mode d'envoi : le coût des erreurs passe de 96 963 € à 61 816 € sur le test. **Mais il n'atteint aucun des critères C1, C2 et C3**, et « tout signaler » reste moins cher (43 756 €). Il n'est donc pas promu en « Production » dans MLflow. Nos essais montrent que la limite vient surtout des données : dans deux modes d'envoi sur quatre, le délai réel semble tiré au hasard.

L'assistant sur les procédures (bonus) fonctionne, cite toujours ses sources et atteint C5 de justesse : 16 bonnes réponses sur 20 après relecture. Une mesure précédente avait donné 15 sur 20.

## 2. Contexte

Chaque matin, le planificateur des expéditions d'un distributeur e-commerce prépare 150 à 200 commandes. Pour chacune, il peut ne rien changer, prioriser l'envoi ou prévenir le client. Un retard non prévu coûte environ 15 €, une fausse alerte environ 4 €. Ces montants sont des estimations du groupe.

## 3. Données

Nous utilisons DataCo Smart Supply Chain (Mendeley Data, licence CC BY 4.0) : 180 519 lignes et 53 colonnes. **Chaque ligne est un article commandé, pas une commande** : le fichier contient 65 752 commandes, et toutes les lignes d'une commande ont la même étiquette. Les scores et les coûts de ce rapport sont donc comptés par ligne.

- **Données personnelles** : nom, e-mail, adresse, coordonnées GPS et identifiants du client ne sont jamais lus.
- **Fuites** : délai réel, statut de livraison, date d'expédition et statut de la commande sont exclus du modèle, car ils ne sont connus qu'après l'expédition.
- **Variables** : 12 colonnes connues à la commande, plus le jour de la semaine, le mois et l'heure.

Le découpage suit les dates, pour ne pas apprendre du futur :

| Partie | Période | Lignes |
|---|---|---|
| Entraînement | 2015 et 2016 | 125 200 |
| Validation | janvier à juin 2017 | 30 950 |
| Test | juillet 2017 à janvier 2018 | 24 369 |

Le test contient 13 670 commandes, dont 55,1 % des lignes en retard. Elles viennent seulement d'Europe et d'Asie-Pacifique : nous ne savons pas mesurer le modèle sur les autres marchés pour cette période.

## 4. Méthode

1. Deux baselines : B1 prédit la classe majoritaire de chaque mode d'envoi, B2 signale toutes les commandes.
2. Deux modèles scikit-learn : une régression logistique et un gradient boosting (`HistGradientBoostingClassifier`).
3. Le seuil est choisi sur la validation. Il minimise 15 € × retards ratés + 4 € × fausses alertes, avec 60 % de lignes signalées au plus. Sans cette limite, le calcul conduit presque à tout signaler, ce qui n'aide pas à trier.
4. Le test sert à mesurer, pas à choisir les réglages.

Chaque entraînement est enregistré dans MLflow avec l'empreinte des données. Les données sont suivies par DVC.

## 5. Résultats sur le test

| | Rappel | Précision | F2 | ROC-AUC | Coût | Lignes signalées |
|---|---|---|---|---|---|---|
| B1, règle par mode d'envoi | 0,545 | 0,849 | 0,587 | – | 96 963 € | 35 % |
| B2, tout signaler | 1,000 | 0,551 | 0,860 | – | 43 756 € | 100 % |
| Régression logistique | 0,746 | 0,673 | 0,730 | 0,752 | 70 569 € | 61 % |
| **Gradient boosting (retenu)** | **0,803** | **0,662** | **0,770** | **0,777** | **61 816 €** | **67 %** |

La limite de 60 % est respectée sur la validation, mais le modèle signale 67 % des lignes du test.

| Critère | Résultat | Atteint |
|---|---|---|
| C1 : coût < 43 756 € (celui de B2) avec 60 % de lignes signalées au plus | 61 816 € et 67 % | **non** |
| C2 : rappel ≥ 0,80 et précision ≥ 0,70 | 0,803 et 0,662 | **non** |
| C3 : ROC-AUC ≥ 0,80 | 0,777 | **non** |
| C4 : une commande < 300 ms (95e centile), lot de 200 < 5 s | 44 ms et 0,31 s | oui |

C4 a été mesuré sur l'API dans un conteneur Docker local. Même en signalant exactement 60 % des lignes du test, le coût du modèle serait de 68 319 €, toujours au-dessus de B2.

**« Tout signaler » coûte moins cher que notre modèle.** C'est une conséquence des coûts choisis : signaler devient rentable dès 21 % de risque, et même les commandes Standard Class sont en retard dans 38 % des cas. Mais une liste qui contient tout n'aide pas le planificateur à choisir ses priorités, et le coût de 4 € suppose qu'il peut traiter toutes les alertes. Le modèle garde donc un intérêt pour trier, pas pour minimiser ce coût à lui seul.

Le rappel dépend aussi du marché : 0,816 en Europe et 0,759 en Asie-Pacifique. Les clients d'Asie-Pacifique seraient donc un peu moins souvent prévenus.

## 6. Pourquoi ces critères ne sont pas atteints

### Essais d'amélioration

Nous avons comparé des variantes sur la validation, avec des variables connues au moment de la commande. Les taux de retard passés n'utilisent que les mois précédents.

| Variante | ROC-AUC | Précision quand le rappel vaut 0,80 |
|---|---|---|
| Modèle retenu | 0,754 | 0,633 |
| Arbres plus simples | 0,754 | 0,630 |
| Arbres plus profonds | 0,754 | 0,635 |
| + taille de la commande | 0,752 | 0,626 |
| + retards passés par pays et région | 0,753 | 0,629 |
| + toutes ces variables | 0,751 | 0,625 |

Aucune variante n'apporte de gain net : les écarts sont de quelques millièmes. Nous gardons donc le modèle le plus simple à expliquer, celui de départ.

Le ROC-AUC reste sous les 0,80 demandés par C3. Sur le test, aucun seuil n'atteint C2 non plus. Avec un rappel de 0,80, la précision ne dépasse pas 0,663. Avec une précision de 0,70, le rappel ne dépasse pas 0,735.

![Précision et rappel du modèle sur le test, avec la zone demandée par C2](resultats/rappel_precision.png)

### Ce que contiennent les données

| Mode d'envoi | Délai promis | Délai réel (entraînement) | Taux de retard | ROC-AUC dans ce mode (test) |
|---|---|---|---|---|
| First Class | 1 jour | toujours 2 jours | 96 % | 0,88 |
| Same Day, avant midi | 0 jour | 0 jour | 0 % | 0,99 (matin et après-midi) |
| Same Day, après midi | 0 jour | 1 jour | 97 % | |
| Second Class | 2 jours | 2 à 6 jours, environ 20 % chacun | 77 % | 0,55 |
| Standard Class | 4 jours | 2 à 6 jours, environ 20 % chacun | 38 % | 0,53 |

Un ROC-AUC de 0,50 correspond au hasard. En Second Class et Standard Class, le modèle ne sait presque pas dire quelle commande sera en retard : le délai réel est réparti également entre 2 et 6 jours, sans lien visible avec nos variables. Une telle régularité est étonnante pour de vraies livraisons, et elle suggère que cette partie du jeu est simulée.

Pour trouver 80 % des retards, il faut signaler une partie des commandes Standard Class, presque au hasard. Si les retards étaient totalement imprévisibles à l'intérieur de chaque mode, la précision attendue serait de 0,648 pour ce rappel. Notre modèle atteint 0,663, à peine mieux. **Avec ces données et sans fuite, C2 nous paraît hors de portée.** C1 l'est encore plus : avec 60 % de lignes signalées, il demande environ 0,85 de rappel et 0,78 de précision.

Ajouter le délai réel ou le statut de livraison donnerait un score presque parfait, mais le modèle serait inutilisable : ces informations n'existent pas encore quand le planificateur décide.

## 7. Architecture et application

```mermaid
flowchart LR
    CSV[(CSV DataCo<br/>suivi par DVC)] --> TRAIN[livrai.train<br/>baselines, modèle, seuils]
    TRAIN --> MLF[(MLflow<br/>runs et registre)]
    TRAIN --> MOD[(models/)]
    MOD --> API[API FastAPI]
    MOD --> CLI[livrai-predict]
    UI[Interface Streamlit] -->|clé API| API
    WEB[Page web] -->|clé API| API
    API --> LOGS[(logs/<br/>prédictions, décisions)]
    LOGS --> DRIFT[livrai.drift]
    CSV --> DRIFT
    API --> INDEX[(index des procédures)]
    API -->|questions| OLLAMA[Ollama<br/>LLM et embeddings locaux]
```

Docker Compose lance l'API et l'interface. Ollama tourne à côté, sur la même machine. GitHub Actions teste le projet et publie l'image.

Les décisions d'architecture sont écrites dans deux ADR :

| ADR | Décision |
|---|---|
| [001](adr/001-modele-et-explication.md) | scikit-learn au lieu de LightGBM, explication par remplacement au lieu de SHAP, seuil choisi par le coût avec 60 % d'alertes au plus |
| [002](adr/002-assistant-procedures.md) | Index numpy au lieu de ChromaDB, `qwen2.5:3b`, pas de réponse sans source, second essai après un refus |


- **API (FastAPI)** : `/v1/predict` pour une commande, `/v1/predict/batch` pour 500 au maximum, `/v1/decisions` pour garder les choix du planificateur. Une clé est obligatoire (401 sans clé). Toute colonne inconnue ou interdite est refusée (422).
- **Explication** : chaque prédiction donne les trois éléments les plus influents.
- **Interface (Streamlit)** : import du CSV du jour, liste triée par risque, boutons accepter et refuser.
- **Tests** : 84 tests automatiques, dont un test de non-régression du score et des tests de comportement du modèle. Un seul a besoin du vrai CSV : il est sauté en CI. GitHub Actions les relance à chaque pull request, construit l'image Docker et vérifie que l'API répond.
- **Déploiement** : Docker Compose, voir [deploiement.md](deploiement.md).
- **MLflow dans Docker** (`docker compose --profile suivi up`) : testé une fois le 24/12/2026. La page affiche les entraînements, leurs réglages et leurs mesures. Les fichiers des modèles n'y sont pas accessibles, car MLflow a enregistré leur chemin sur le PC ; pour les voir, lancer `mlflow ui` sur le PC.

![Interface avec le modèle entraîné et des commandes d'exemple inventées](captures/interface.png)

## 8. Technologies des TP dans le projet

| TP | Technologie | Où dans LivrAI |
|---|---|---|
| 0 | pandas, NumPy, scikit-learn, pytest | `livrai/data.py`, `livrai/train.py`, `tests/` |
| 1 | FastAPI, Pydantic, Uvicorn | `livrai/api/` |
| 2 | Clé API, CORS, client HTML/JavaScript | `livrai/api/security.py`, `web/index.html` |
| 3 | Streamlit, client HTTP (httpx) | `ui/app.py`, `livrai/client.py` |
| 4 | Package Python et commande dans le terminal | `pyproject.toml`, commande `livrai-predict` |
| 5 | MLflow, DVC | `livrai/tracking.py`, `dvc.yaml` |
| 6 | Docker, Docker Compose | `Dockerfile`, `compose.yaml` |
| 7 | GitHub Actions, ruff, image sur ghcr.io, déploiement, surveillance, dérive | `ci-projet.yml`, `deploy/`, `/stats`, `livrai/drift.py`, `livrai/simulate.py` |
| 8 | LLM local (Ollama), réponse JSON imposée par un schéma, embeddings, recherche par le sens | `livrai/rag/ollama.py`, `livrai/rag/index.py` |
| 9 | RAG avec sources, rôles et documents réservés, protection contre les ordres cachés | `livrai/rag/answer.py`, `/v1/question`, `/v1/reindex` |
| 10 | Seuil choisi par le coût, explication d'une alerte, importance des variables, tests de comportement, fiche du modèle | `livrai/metrics.py`, `livrai/predict.py`, `livrai/importance.py`, `tests/test_comportement.py`, [fiche-modele.md](fiche-modele.md) |

La publication sur ghcr.io se déclenche avec un tag `livrai-v…`.

![Page web en HTML et JavaScript, avec une commande d'exemple](captures/page_web.png)

### Dérive mesurée sur les vraies données

Nous avons comparé la période de test à l'entraînement. Trois variables dépassent la limite : le marché (54 % des lignes ont changé de catégorie), le rayon (21 %) et le prix du produit (0,58 écart-type). Le mode d'envoi, la variable la plus utile, ne bouge pas (1 %). En service, ce contrôle demanderait donc de vérifier les données puis de réentraîner.

## 9. Bonus : assistant sur les procédures

L'assistant répond aux questions du planificateur à partir de 13 procédures fictives, écrites pour le projet. Un 14e document est réservé à la clé administrateur : les autres clés n'y ont pas accès. Il a été ajouté après les mesures ci-dessous et ne les change pas, car le planificateur ne le voit jamais. Il cherche les trois passages les plus proches, les donne à un LLM local (`qwen2.5:3b`, avec Ollama) et vérifie les sources citées. Aucune question ne sort de la machine.

Une réponse compte si elle cite le bon document et donne la bonne information. Un contrôle automatique cherche les faits attendus, puis chaque réponse est relue, car ce contrôle laisse passer des erreurs. Cette relecture a été faite avec Claude, puis vérifiée par le groupe. Chaque mesure porte sur 20 questions nouvelles, jamais utilisées pour régler l'assistant.

| Mesure | Contrôle automatique | Après relecture | C5 (16 sur 20) |
|---|---|---|---|
| 1. `qwen2.5:1.5b` | 16 | 15 | non |
| 2. `qwen2.5:3b` | 15 | 15 | non |
| 3. `qwen2.5:3b` avec un second essai après un refus (**version retenue**) | 19 | **16** | **oui, de justesse** |

Dans les trois mesures, aucune réponse n'a été donnée sans source.

**Ce qui a changé entre les mesures 2 et 3.** Quatre des cinq erreurs de la mesure 2 étaient des refus à des questions fermées, comme « Peut-on cumuler un bon d'achat et le remboursement ? ». Maintenant, après un refus, l'assistant fait un second essai : il doit recopier la phrase du document qui répond, et le code vérifie que cette phrase existe. L'interface affiche cette phrase.

**Les quatre erreurs de la mesure 3 :**

- Same Day demandé à midi : il propose Same Day, alors que l'heure limite est 11 h 30.
- Colis Standard Class sans mouvement : il annonce 4 jours au lieu de 48 heures.
- Droits de douane pour 200 euros : il cite la bonne règle, puis conclut que le client ne paie pas.
- Supplément pour passer de Same Day à First Class : la réponse est juste, mais la source n'est pas la bonne.

**Limites de cette note.**

- Trois de ces erreurs sont des procédures fausses, écrites avec assurance et avec une vraie source. C'est plus grave qu'un refus.
- D'autres réponses justes contiennent un détail ajouté par le LLM. Exemple, la question 9 (« Que se passe-t-il si le client ne répond pas au message de retard ? ») : la réponse dit bien que la commande suit son cours après 24 heures. Mais elle ajoute que le service client « ne peut alors pas promettre de remboursement et ne peut pas résoudre la situation de manière proactive », ce que la procédure ne dit pas pour ce cas. **Notée strictement, cette réponse serait fausse : la note serait de 15 sur 20 et C5 ne serait pas atteint.**
- L'assistant a répondu « Non » à une des 5 questions hors sujet (« Peut-on livrer un colis le dimanche ? »), avec une citation sans rapport. La mesure 2 les avait toutes refusées : répondre plus souvent a ce coût.
- Avec 20 questions, un écart d'une réponse n'est pas significatif.

Le temps médian est de 13 secondes par question, sur 4 cœurs et sans carte graphique. Détail des réponses : `resultats/rag_premier_essai.json`, `resultats/rag_deuxieme_essai.json` et `resultats/rag.json`. Dans ce dernier, `correctes` (19) est le contrôle automatique et `correctes_apres_relecture` (16) est la note retenue ; les quatre erreurs y sont marquées.

L'interface rappelle donc de vérifier la réponse dans le document cité.

![Réponse de l'assistant avec sa source](captures/assistant.png)

## 10. Coût, risques et limites

### Coût

| Poste | Mesure |
|---|---|
| Entraînement | quelques secondes, sans carte graphique |
| Prédiction | 44 ms pour une commande, 0,31 s pour un lot de 200 |
| Mémoire de l'API au repos | environ 100 Mo |
| Taille | 1,5 Mo pour le modèle, 1,1 Go pour l'image Docker |
| Assistant | par question : 1 appel d'embedding, puis 1 appel au LLM, ou 2 après un refus ; 13 secondes en médiane |
| Modèles de l'assistant | environ 2,5 Go à télécharger une fois |
| Services payants | aucun : le LLM est local, donc aucun appel n'est facturé |

Trier les commandes n'appelle jamais le LLM. Le coût des erreurs du modèle est dans la section 5.

### Risques

| Risque | Ce qui est fait | Ce qui reste |
|---|---|---|
| Retard non signalé (20 % des retards du test) | Seuil choisi par le coût, le planificateur décide | Une ligne en retard sur cinq n'est pas signalée |
| Trop de fausses alertes (une sur trois) | Deux niveaux d'alerte, trois raisons affichées | Le planificateur peut finir par les ignorer |
| Marché moins bien servi | Rappel mesuré par marché | 0,759 en Asie-Pacifique contre 0,816 en Europe |
| Données qui changent | `livrai.drift` | Le contrôle est lancé à la main |
| Procédure fausse donnée par l'assistant | Source obligatoire et vérifiée | 3 réponses fausses sur 20 |
| Accès non autorisé | Clé obligatoire, CORS limité, ports ouverts sur la machine seulement | Une seule clé pour tous les planificateurs |
| Données personnelles | Jamais lues, refusées par l'API | – |
| Ordres cachés dans un document | Phrases suspectes retirées à l'indexation | Le filtre ne reconnaît que des tournures connues |

### Limites et suites


- Les données datent de 2015 à 2018 et viennent d'une seule entreprise. Elles semblent en partie simulées.
- Il manque le transporteur, la météo et la charge de l'entrepôt. Ce sont les premières informations à collecter pour améliorer le modèle.
- Le modèle ne remplace pas la décision du planificateur et ne doit pas servir à écarter un client ou une région.
- Les coûts de 15 € et 4 € sont à vérifier avec le métier, car ils décident du seuil.
- L'assistant peut donner une procédure fausse avec une source réelle. Un modèle plus grand est la première piste, avec une nouvelle mesure sur d'autres questions.

## 11. Refaire les mesures

```bash
dvc repro                          # entraînement et mesures : models/metrics.json
python -m livrai.train --modele logreg     # remplace models/ : relancer ensuite python -m livrai.train
python src/essais_modele.py        # section 6 : docs/resultats/
python -m livrai.rag.evaluate      # section 9, avec Ollama lancé
```
