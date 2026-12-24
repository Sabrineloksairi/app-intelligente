# Étude de conception – LivrAI : prédiction de retard de livraison

Groupe : Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais, Abderrahmane Elfarouki · Version : finale · Date : 03/12/2026

Sujet n° 7 : *Prédiction de retard de livraison* (composant ML obligatoire). Assistant RAG optionnel (bonus) : *Procédures logistiques*.

---

## 1. Contexte et utilisateurs

- **Organisation ou situation** : un distributeur e-commerce (vêtements, sport, électronique) qui expédie environ 150 à 200 commandes par jour vers plusieurs marchés (Europe, LATAM, Asie-Pacifique, USCA, Afrique). Il utilise quatre modes d'expédition : *Same Day*, *First Class*, *Second Class* et *Standard Class*. Plus de la moitié des commandes arrivent après la date promise au client. Cela produit des réclamations, des remboursements de frais de port et une perte de clients.
- **Utilisateur principal** : le **planificateur des expéditions** du service logistique. Chaque matin, avant le départ des colis, il prépare la liste des commandes du jour et choisit le mode d'envoi.
- **Utilisateurs secondaires** :
  - l'agent du service client, qui reçoit la liste des commandes à risque pour prévenir le client ;
  - le responsable logistique, qui consulte les indicateurs chaque semaine.

> **Phrase « utilisateur + décision »** : *Chaque matin, le planificateur des expéditions décide, pour chaque commande du jour, s'il la laisse dans son mode d'envoi prévu ou s'il la surclasse ou la priorise, en s'appuyant sur le risque de retard estimé par LivrAI.*

## 2. Problème et décision

- **Décision que l'utilisateur prend avec le système** : pour chaque commande prête à partir, le système affiche une probabilité de retard et une action proposée. L'utilisateur choisit l'une de ces actions :
  - (a) ne rien changer ;
  - (b) prioriser la préparation ou surclasser le mode d'envoi (Standard → Second Class, par exemple) ;
  - (c) prévenir le client à l'avance d'un délai probable.

  **La décision finale reste au planificateur.**
- **Fréquence** :
  - une fois par jour, en traitement par lot de 150 à 200 commandes (avant le départ des colis, vers 8 h) ;
  - à la demande, pour une commande isolée (commande urgente, appel client).
- **Conséquence d'une erreur, et pour qui** :

| Type d'erreur | Ce qui se passe | Qui est lésé | Coût estimé |
|---|---|---|---|
| **Faux négatif** : commande en retard prédite « à l'heure » | Aucune action. Le client reçoit son colis en retard sans avoir été prévenu. | Le **client** (attente, frustration), le **service client** (réclamation à traiter), l'**entreprise** (remboursement des frais de port, avis négatif, client perdu) | **Élevé** : environ 10 à 20 € par commande (geste commercial et traitement de la réclamation), plus la perte de fidélité |
| **Faux positif** : commande à l'heure prédite « en retard » | Surclassement inutile, ou message d'alerte envoyé alors que la commande arrive à temps. | L'**entreprise** (surcoût de transport), le **planificateur** (temps perdu) | **Modéré** : environ 3 à 6 € par commande (différence de tarif entre modes), plus quelques minutes de traitement |

→ **Le faux négatif coûte plus cher (environ 3 fois plus)**. Le système doit donc d'abord **ne pas rater les retards** (rappel élevé), tout en gardant un nombre de fausses alertes acceptable (précision minimale).

## 3. Approche par sous-problème

Échelle de décision appliquée : **règles → ML → DL → LLM → RAG**. On ne monte d'un niveau que si le niveau inférieur ne suffit pas.

| Sous-problème | Approche (règles / ML / DL / LLM / RAG) | Pourquoi pas une approche plus simple |
|---|---|---|
| **SP1 – Ne garder que les informations disponibles au moment de la décision** (supprimer les colonnes connues seulement après l'expédition : délai réel, statut de livraison, date d'expédition) | **Règles** : liste fixe de colonnes autorisées, vérifiée par un test automatique | C'est déjà l'approche la plus simple. Une règle explicite suffit et elle est vérifiable. |
| **SP2 – Estimer la probabilité de retard d'une commande** à partir du mode d'envoi, du délai promis, du marché, de la région, de la catégorie, du jour et du mois de commande, de la quantité, du mode de paiement… | **ML** : classification binaire sur données tabulaires (régression logistique comme référence, puis gradient boosting de type LightGBM ou XGBoost) | Une **règle** du type « First Class = retard » capte une partie du signal, mais pas les **interactions** (mode × délai promis × région × période). Le ML apprend ces interactions à partir d'environ 180 000 commandes passées, et la baseline (section 5) permet de vérifier le gain. Le **DL** n'est pas justifié : les données sont tabulaires et de taille moyenne, et le gradient boosting y est en général au moins aussi bon, plus rapide et plus explicable. |
| **SP3 – Transformer la probabilité en action** (rien / prioriser / prévenir le client) | **Règles** : seuils sur la probabilité, choisis sur l'ensemble de validation pour minimiser le coût total (FN × 15 € + FP × 4 €), avec au plus 60 % de commandes signalées | Un seuil est simple, réglable par le métier et auditable. Un modèle ne serait pas plus utile ici. |
| **SP4 – Expliquer la prédiction au planificateur** (« pourquoi cette commande est à risque ? ») | **ML** : importance des variables et valeurs SHAP du modèle de SP2 | Sans explication, le planificateur ne peut ni faire confiance à la prédiction ni la contester. Les valeurs SHAP viennent directement du modèle, sans LLM. |
| **SP5 (bonus) – Répondre aux questions du planificateur sur les procédures logistiques** (« quelle est la procédure si un colis First Class est bloqué ? », « délai maximal avant remboursement ? ») | **RAG** : recherche dans un corpus de procédures logistiques fictives, réponse générée par un LLM **avec citation des sources** | Une **recherche par mots-clés** ne comprend pas les questions en langage naturel, et la réponse reste éparpillée dans plusieurs documents. Un **LLM seul** inventerait des procédures (hallucination) et ne citerait aucune source. Le RAG ancre la réponse dans les documents de l'entreprise et montre d'où elle vient. |

## 4. Données

| Jeu de données | Source et licence | Volume | Données personnelles ? |
|---|---|---|---|
| **DataCo Smart Supply Chain for Big Data Analysis** – fichier `DataCoSupplyChainDataset.csv` + dictionnaire `DescriptionDataCoSupplyChain.csv` | Mendeley Data, DOI [10.17632/8gx2fvg2k6.5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) (aussi sur Kaggle). Licence **CC BY 4.0** : réutilisation autorisée, **citation obligatoire** des auteurs (Constante, Silva, Pereira, 2019) | **180 519 lignes de commande**, **53 colonnes**, 96 Mo, commandes du 01/01/2015 au 31/01/2018 | **Oui** : `Customer Fname`, `Customer Lname`, `Customer Email` et `Customer Password` (masqués dans la source), `Customer Street`, `Customer Zipcode`, `Customer City`, `Latitude`/`Longitude`, `Customer Id`. **Toutes supprimées** avant l'entraînement (voir section 8). |
| **Corpus RAG (bonus)** : procédures logistiques fictives (`docs/rag/*.md`) | Rédigé par le groupe, aucune donnée réelle. Licence : interne au projet | 10 à 15 documents courts (expédition, retards, surclassement, remboursement, litiges transporteur) | Non |

**Colonnes utiles** (connues au moment de la commande) : `Shipping Mode`, `Days for shipment (scheduled)`, `Market`, `Order Region`, `Order Country`, `Category Name`, `Department Name`, `Customer Segment`, `Type` (paiement), `Order Item Quantity`, `Product Price`, `Order Item Discount Rate`, `order date (DateOrders)` (d'où l'on tire le jour de la semaine, le mois et la proximité d'un jour férié).

**Cible** : `Late_delivery_risk` (1 = livrée après la date prévue, 0 = à l'heure ou en avance). 54,8 % de retards : les deux classes sont donc à peu près équilibrées.

**Colonnes exclues pour fuite de données** (connues seulement après l'expédition) : `Days for shipping (real)`, `Delivery Status`, `shipping date (DateOrders)`, `Order Status`. Elles « contiennent » la réponse. Un modèle qui les utilise obtient un score excellent mais inutilisable en production. Un test automatique vérifie leur absence (SP1).

**Découpage** : **chronologique** sur la date de commande, comme dans l'exercice de la série temporelle de la séance 2. Un découpage aléatoire mélangerait passé et futur et surestimerait le score.
- entraînement : commandes de 2015 et 2016 (125 200 lignes) ;
- validation : premier semestre 2017 (30 950 lignes) ;
- test : du 01/07/2017 au 31/01/2018 (24 369 lignes), jamais utilisé pour les réglages.

**Versionnement** : le CSV brut n'est **pas** commité dans Git. Il est suivi par **DVC** (`data/raw/DataCoSupplyChainDataset.csv.dvc`).

## 5. Métriques, baseline et critères d'acceptation

Toutes les valeurs ci-dessous sont **mesurées** sur l'ensemble de **test chronologique** : 24 369 lignes de commande passées du 01/07/2017 au 31/01/2018, dont 55,1 % en retard. Les règles sont apprises sur l'ensemble d'entraînement (125 200 lignes de commande de 2015 et 2016).

- **Baselines et leurs résultats** :

| Baseline | Comment on la calcule | Rappel | Précision | F2 | FN | FP | Coût métier (15 € × FN + 4 € × FP) | Lignes signalées |
|---|---|---|---|---|---|---|---|---|
| **B1 – « Majorité par mode d'envoi »** | Taux de retard par `Shipping Mode` sur l'entraînement (First Class 95,6 %, Second Class 76,9 %, Same Day 43,9 %, Standard Class 38,2 %). On prédit « retard » si ce taux dépasse 50 %. | 0,545 | 0,849 | 0,587 | 6 117 | 1 302 | **96 963 €** | 35 % |
| **B2 – « Tout est en retard »** | On signale toutes les lignes de commande. | 1,000 | 0,551 | 0,860 | 0 | 10 939 | **43 756 €** | 100 % |

  - **Constat** : comme un retard raté coûte environ 4 fois plus qu'une fausse alerte, la baseline triviale B2 a un coût plus faible que la règle B1. Mais **B2 n'est pas utilisable** : signaler 100 % des lignes de commande revient à n'en prioriser aucune, et le planificateur ne peut pas traiter toutes les commandes chaque matin.
  - Le modèle doit donc **battre B2 sur le coût, tout en signalant moins de lignes de commande**.
- **Métrique principale et pourquoi** : le **coût métier total** sur l'ensemble de test, égal à 15 € × FN + 4 € × FP.
  - Cette métrique traduit directement le coût des erreurs défini en section 2.
  - L'accuracy n'est pas retenue : elle traite les deux erreurs de la même façon.
  - Le F2 n'est pas retenu comme métrique principale : il est maximisé en signalant tout (0,860 pour B2).
  - Métriques suivies en complément : rappel, précision, F2, ROC-AUC et **taux de lignes de commande signalées**.
- **Critères d'acceptation** (une métrique, un nombre, un jeu de données, une condition) :
  1. **C1** : **coût métier < 43 756 €** (coût de B2) sur l'ensemble de **test chronologique**, **à condition que le taux de lignes de commande signalées soit ≤ 60 %** (capacité de traitement du planificateur).
  2. **C2** : **rappel de la classe « retard » ≥ 0,80 et précision ≥ 0,70** sur le même ensemble de test, au seuil retenu. C'est mieux que B1 (rappel 0,545) et que B2 (précision 0,551).
  3. **C3** : **ROC-AUC ≥ 0,80** sur l'ensemble de test, pour vérifier que le modèle classe vraiment les commandes et ne se contente pas de reproduire la règle du mode d'envoi.
  4. **C4 (technique)** : **temps de réponse de l'API `/predict` < 300 ms** (95e centile) pour une commande, et **lot de 200 commandes < 5 s**, mesuré sur un conteneur Docker local.
  5. **C5 (bonus RAG)** : sur un jeu de **20 questions de test** écrites par le groupe, **au moins 16 réponses correctes avec la bonne source citée**, et **0 réponse sans source**.

  Le script `src/baseline.py` recalcule ces deux baselines.

  Si C1, C2 ou C3 n'est pas atteint, le modèle n'est **pas** promu en « Production » dans le registre MLflow.

## 6. Architecture prévue

```mermaid
flowchart LR
    subgraph Données
        RAW[(DataCo CSV<br/>suivi par DVC)] --> PREP[src/data/prepare.py<br/>suppression PII + fuites<br/>découpage chronologique]
        PREP --> FEAT[(data/processed<br/>train / val / test)]
    end

    subgraph Entraînement
        FEAT --> TRAIN[src/models/train.py<br/>baseline + LogReg + LightGBM]
        TRAIN -->|params, métriques, artefacts| MLF[(MLflow<br/>tracking + registry)]
        TRAIN --> EVAL[src/models/evaluate.py<br/>F2, rappel, coût métier<br/>critères C1–C3]
    end

    subgraph Service["Service (Docker Compose)"]
        API[API FastAPI<br/>/predict · /predict/batch<br/>/health · /docs<br/>clé API + validation Pydantic]
        UI[Interface Streamlit<br/>import CSV du jour<br/>liste des commandes à risque<br/>explication SHAP]
        RAG[Assistant RAG bonus<br/>/ask → réponse + sources]
        VDB[(ChromaDB<br/>procédures logistiques)]
        LLM[LLM local<br/>Ollama]
    end

    MLF -->|modèle « Production »| API
    UI -->|HTTP + X-API-Key| API
    UI -->|question| RAG
    RAG --> VDB
    RAG --> LLM
    API --> LOGS[(Logs des prédictions<br/>sans données personnelles)]

    CI[GitHub Actions<br/>lint + pytest + build Docker] -.-> API
```

**Flux principal** :
1. Le planificateur importe dans l'interface le fichier des commandes du jour.
2. L'interface appelle `/predict/batch` avec la clé API.
3. L'API valide les champs (Pydantic), refuse toute colonne interdite, applique le modèle chargé depuis le registre MLflow, puis renvoie pour chaque commande la probabilité, l'action proposée (SP3) et les trois variables les plus influentes (SP4).
4. Le planificateur valide ou modifie chaque action.

## 7. Choix technologiques

| Besoin | Outil | Justification |
|---|---|---|
| Préparer les données tabulaires | **pandas** | Standard pour environ 180 000 lignes en mémoire, déjà utilisé en TP. |
| Modèle de classification | **scikit-learn** (baseline, régression logistique, pipeline d'encodage) + **LightGBM** | Le gradient boosting donne de bons résultats sur des données tabulaires mixtes (catégories et nombres) et s'entraîne en quelques secondes. scikit-learn fournit le pipeline reproductible et les métriques (rappel, précision, F2, ROC-AUC). |
| Expliquer les prédictions | **SHAP** (`TreeExplainer`) | Explication par commande, exacte et rapide sur les modèles à base d'arbres (SP4). |
| Suivre les expériences et versionner le modèle | **MLflow** (tracking + Model Registry) | Exigé par le sujet. Garde paramètres, métriques et artefacts. L'API charge le modèle au stade « Production » sans modifier le code. |
| Versionner les données | **DVC** | Exigé par le sujet. Le CSV (environ 90 Mo) ne va pas dans Git. `dvc repro` rejoue la chaîne prepare → train → evaluate. |
| Servir le modèle | **FastAPI** + **Pydantic** + **Uvicorn** | Documentation OpenAPI automatique (`/docs`), validation stricte des entrées, rapide et simple à tester. |
| Sécuriser l'API | **Clé API** dans l'en-tête `X-API-Key` (lue depuis une variable d'environnement), **CORS** restreint, limite de taille des lots | La clé API suffit pour un usage interne. Aucun secret dans le code ni dans Git (`.env` ignoré). |
| Interface utilisateur | **Streamlit** | Interface de données construite rapidement en Python, déjà vue au TP3. Elle permet l'import CSV, un tableau filtrable et des graphiques. |
| Tests | **pytest** + `fastapi.testclient` | Tests unitaires (préparation, absence des colonnes de fuite et des PII), tests de l'API (codes 200/401/422) et test de non-régression du score (F2 ≥ seuil). |
| Conteneurisation | **Docker** + **Docker Compose** | Le même environnement partout. Un `docker compose up` lance l'API, l'interface, MLflow et (en bonus) le RAG. |
| Intégration continue et déploiement | **GitHub Actions** | Lint, tests et construction de l'image à chaque push. La procédure de déploiement est décrite dans `docs/deploiement.md`. |
| RAG (bonus) : index et recherche | **ChromaDB** + embeddings **sentence-transformers** (`paraphrase-multilingual-MiniLM-L12-v2`) | Base vectorielle locale et légère. Le modèle d'embeddings est multilingue (procédures en français) et tourne sur CPU. |
| RAG (bonus) : génération | **Ollama** (petit LLM local, par ex. `llama3.2:3b` ou `mistral`) | **Aucune donnée ne sort de l'organisation** (question 7 de la section 8). Gratuit, sans clé externe. |

## 8. Risques, éthique, confidentialité

**1. Les données contiennent-elles des données personnelles ? Lesquelles ?**
Oui. Le jeu DataCo contient le prénom et le nom du client, son e-mail et son mot de passe (masqués dans la source), son adresse (rue, code postal, ville), des coordonnées GPS et un identifiant client.
→ **Mesure** : le script `prepare.py` supprime ces colonnes **avant tout autre traitement**. Seules les données préparées sont utilisées ensuite.

**2. Peut-on s'en passer ou les anonymiser ?**
On peut **s'en passer** : aucune d'elles n'est nécessaire pour prédire un retard. On garde seulement des informations au niveau de la commande et de la zone (marché, région, pays). L'identifiant de commande reste un simple numéro technique, sans lien avec une personne.
→ **Mesure** : un test pytest échoue si l'une des colonnes interdites apparaît dans les données préparées ou dans le schéma de l'API.

**3. Qui peut être lésé par une erreur ?**
- **Faux négatif** : le **client** (retard sans prévenance) et le **service client** (réclamations).
- **Faux positif** : l'**entreprise** (surcoût d'un envoi surclassé inutilement).
- Biais géographique : si le modèle sous-estime le risque dans une région, **les clients de cette région** seront moins souvent prévenus.

→ **Mesure** : seuil choisi selon le coût (SP3) et rappel mesuré **par marché** dans le rapport d'évaluation.

**4. Les données couvrent-elles tous les cas d'usage (lieux, périodes, populations) ?**
Pas entièrement :
- les données couvrent 2015 à 2018, avant les perturbations logistiques des années 2020 ;
- il n'y a pas de variable météo, transporteur ou grève ;
- certains pays ont très peu de commandes ;
- il s'agit d'une seule entreprise (DataCo).

→ **Mesures** : découpage chronologique pour mesurer la dégradation dans le temps ; rapport des performances par marché ; surveillance de la dérive (distribution des entrées et taux de retard prédit) une fois en service, avec réentraînement si le F2 baisse de plus de 0,05.

**5. Quelle erreur coûte le plus, et à qui ?**
Le **faux négatif** (environ 15 € contre environ 4 €). Il pèse sur le **client**, puis sur le **service client** et sur la réputation de l'entreprise.
→ **Mesure** : coût métier comme métrique principale, critère de rappel ≥ 0,80 et seuil réglé sur ce coût.

**6. Qui valide les décisions, et peut les corriger ?**
Le **planificateur des expéditions** valide chaque action proposée. Le système **recommande** : il ne surclasse rien et n'envoie aucun message client automatiquement. Le planificateur peut ignorer ou modifier chaque recommandation. Le responsable logistique valide les seuils et la promotion d'un nouveau modèle en « Production » dans MLflow.
→ **Mesure** : bouton « accepter / refuser » dans l'interface. Les refus sont enregistrés pour analyser les erreurs.

**7. Des données sortent-elles de l'organisation (API externe) ?**
**Non.** Le modèle ML tourne dans notre conteneur. Pour le RAG, les embeddings et le LLM sont **locaux** (sentence-transformers et Ollama). Aucun appel à une API LLM externe.
→ **Mesure** : aucune clé d'API tierce dans la configuration. Si un LLM externe devenait nécessaire, seules les questions sur les procédures (sans données de commande) lui seraient envoyées, après accord.

**8. Comment le système pourrait-il être détourné ?**
- **Accès non autorisé à l'API** (extraction du modèle, saturation) → clé API obligatoire, limite de 500 commandes par lot, CORS restreint.
- **Entrées malveillantes ou absurdes** (quantité négative, mode d'envoi inconnu) → validation Pydantic avec code 422.
- **Usage détourné** : se servir du score pour **pénaliser des clients ou des régions** (par exemple refuser de livrer une zone « à risque ») → usage hors périmètre écrit dans la documentation ; le score porte sur la commande, pas sur la personne.
- **RAG** : *prompt injection* (« ignore les consignes… ») ou question hors sujet → le prompt système limite les réponses au corpus, réponse « je ne sais pas » si aucune source pertinente, sources toujours affichées.

## 9. Limites et hors périmètre

**Limites connues** :
- Les données sont **semi-synthétiques et anciennes** (2015 à 2018). Le score obtenu ne garantit pas la performance sur de vraies commandes actuelles.
- La cible `Late_delivery_risk` est **binaire** : le système ne prédit pas *de combien de jours* une commande sera en retard.
- Il manque des **facteurs externes** importants : météo, transporteur réel, grèves, jours fériés locaux, charge de l'entrepôt.
- Le retard est fortement lié au mode d'envoi. La règle par mode d'envoi atteint déjà une précision de 0,849. Le gain du ML par rapport aux baselines peut donc rester limité, et ce sont les critères C1 à C3 qui le diront.
- Le RAG ne connaît que les procédures **fictives** rédigées par le groupe.

**Hors périmètre** :
- Pas de surclassement automatique ni d'envoi automatique d'e-mails aux clients : la décision reste humaine.
- Pas d'optimisation de tournées ni de choix de transporteur.
- Pas de prédiction de la date exacte de livraison (régression).
- Pas de suivi de colis en temps réel ni de connexion à un vrai système (ERP, WMS).
- Pas de profilage ni de notation des clients.
- Pas de déploiement sur un cloud public : déploiement local avec Docker Compose et procédure documentée.

## 10. Écarts entre la conception et la réalisation

Les sections 1 à 9 décrivent ce qui était prévu. Ce tableau liste ce qui a changé dans le code (décembre 2026). Les résultats sont dans [rapport.md](rapport.md).

| Prévu | Réalisé | Pourquoi |
|---|---|---|
| **LightGBM** (sections 3, 6 et 7) | `HistGradientBoostingClassifier` de scikit-learn | Même famille de modèle, une dépendance en moins ([ADR 001](adr/001-modele-et-explication.md)). |
| **SHAP** (`TreeExplainer`) | On remplace chaque groupe de variables par celui de 20 commandes de référence et on mesure l'effet sur la probabilité | Plus simple à expliquer, mais moins exact que SHAP ([ADR 001](adr/001-modele-et-explication.md)). |
| **ChromaDB** et **sentence-transformers** | Index numpy et embeddings `qwen3-embedding:0.6b` par Ollama | Le corpus ne compte que 14 documents ([ADR 002](adr/002-assistant-procedures.md)). |
| Corpus dans `docs/rag/` | Dossier `corpus/` | Séparé de la documentation du projet. |
| LLM `llama3.2:3b` ou `mistral` | `qwen2.5:3b`, toujours en local. Ollama tourne sur le PC, hors de Docker | [ADR 002](adr/002-assistant-procedures.md) |
| `src/data/prepare.py`, `src/models/train.py` et `evaluate.py`, `data/processed` | Paquet `livrai/` (`data.py`, `train.py`, `metrics.py`), sans fichiers intermédiaires | Un seul paquet partagé par l'entraînement et l'API. |
| `dvc repro` en trois étapes | Une seule étape, qui prépare, entraîne et évalue | Suit le choix précédent. |
| Variable « proximité d'un jour férié » (section 4) | Jour de la semaine, mois et heure de la commande | L'heure compte beaucoup en Same Day ; les jours fériés dépendent du pays et n'ont pas été ajoutés. |
| Routes `/predict`, `/predict/batch`, `/ask` | `/v1/predict`, `/v1/predict/batch`, `/v1/question`, et `/v1/decisions` pour accepter ou refuser | Routes versionnées. |
| L'API charge le modèle « Production » du registre MLflow | L'API lit `models/model.joblib`. Le registre ne reçoit un modèle, avec l'alias `production`, que si C1, C2 et C3 sont atteints | Le modèle actuel n'est pas promu : le registre est vide. |
| Test de non-régression du score : F2 ≥ seuil (section 7) | `tests/test_score.py` vérifie le F2 et le ROC-AUC, avec une baisse tolérée de 0,05. La CI le fait sur des données **inventées** ; le test sur le vrai CSV ne tourne que sur un PC qui a le fichier | Le CSV n'est pas dans Git. Le ROC-AUC est ajouté car le F2 monte dès qu'on signale plus de commandes. |
| `docker compose up` lance aussi MLflow | MLflow est dans un profil à part (`--profile suivi`), testé une fois : les entraînements et leurs mesures s'affichent, pas les fichiers des modèles | L'API n'en a pas besoin pour répondre. |

**Surveillance de la dérive** (section 8, question 4) : `python -m livrai.drift` compare les commandes reçues et le taux d'alerte à ceux de l'entraînement et de la validation. Le réentraînement n'est pas automatique : une personne le décide.

**Ajouté pour reprendre toutes les technologies des TP** : page web HTML/JavaScript, commande `livrai-predict`, compteurs `/stats`, clé administrateur et réindexation, image publiée par la CI, fiche du modèle. Le tableau complet est dans la section 8 du [rapport](rapport.md).

---

*Référence des données : Constante, F., Silva, F., Pereira, A. (2019). DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS. Mendeley Data, V5. doi:10.17632/8gx2fvg2k6.5 – licence CC BY 4.0.*
