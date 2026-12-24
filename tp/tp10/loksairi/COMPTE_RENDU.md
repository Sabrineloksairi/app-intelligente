# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** app-intelligente  ·  **Membre :** Sabrine Loksairi (`tp/tp10/loksairi`)  ·  **Date :** jeudi 24/12/2026, de 11 h 30 à 12 h 30

> Travail individuel : tout le code de ce dossier est le mien, aucun code partagé avec les autres membres.
> Captures dans `captures/` (01 à 10).

---

## 1. Mise en place (dans `tp/tp10/loksairi`)

Branche `tp10` créée depuis `main`, starter copié dans `tp/tp10/loksairi`, `ci.yml` du TP10 placé à la racine
(`.github/workflows/ci.yml`, `working-directory: tp/tp10/loksairi`). Venv du TP7 réutilisé (mêmes bibliothèques),
`pip install -e .`, puis `python -m maintai.dataset` et `python -m maintai.train`.

Dernière ligne de `python -m pytest` avant d'écrire le moindre code (24/12/2026, 11 h 47) — capture `01-pytest-starter.png` :

```
========== 27 failed, 106 passed, 4 warnings in 51.74s ==========
```

Les 27 échecs : 9 dans `test_evaluation.py`, 7 dans `test_explain.py` et `test_explain_api.py`, 11 dans
`test_comportement.py` et `test_model_card.py`, comme prévu.

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction (écrite avant d'exécuter).** Le seuil le moins cher sera **plus bas que 0,3**. Une panne ratée coûte
10 000 DH, presque 7 fois une fausse alerte (1 500 DH) : il vaut mieux alerter plus souvent, quitte à avoir des fausses
alertes, pour rater moins de pannes. Le calcul théorique va dans ce sens : 1 500 / (1 500 + 10 000) ≈ 0,13.

Mes fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    vp = fp = fn = vn = 0
    for y, p in zip(y_vrai, proba):
        alerte = p >= seuil
        if alerte and y == 1:
            vp += 1
        elif alerte:
            fp += 1
        elif y == 1:
            fn += 1
        else:
            vn += 1
    return {"vp": vp, "fp": fp, "fn": fn, "vn": vn}


def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    vp, fp, fn = m["vp"], m["fp"], m["fn"]
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * rappel * precision / (rappel + precision) if rappel + precision else 0.0
    return {"rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3)}


def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return m["fn"] * cout_panne + m["fp"] * cout_alerte


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(lignes, key=lambda ligne: (ligne["cout"], -ligne["seuil"]))


def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # p × cout_panne > (1 - p) × cout_alerte  <=>  p > cout_alerte / (cout_alerte + cout_panne)
    return cout_alerte / (cout_alerte + cout_panne)
```

`python -m pytest tests/test_evaluation.py` : `9 passed` (capture `02-test-evaluation.png`).

Sortie de `python -m maintai.evaluation` (capture `03-tableau-seuils.png`) :

```
 seuil   VP   FP   FN   VN  rappel précision     F1   coût (DH)
  0.05  132  229    4  635   0.971     0.366  0.531     383,500
  0.10  125  163   11  701   0.919     0.434  0.590     354,500
  0.15  119  119   17  745   0.875     0.500  0.636     348,500  <- le moins cher
  0.20  114   96   22  768   0.838     0.543  0.659     364,000
  0.25  108   78   28  786   0.794     0.581  0.671     397,000
  0.30  102   62   34  802   0.750     0.622  0.680     433,000
  0.35   98   53   38  811   0.721     0.649  0.683     459,500
  0.40   93   47   43  817   0.684     0.664  0.674     500,500
  0.45   87   37   49  827   0.640     0.702  0.669     545,500
  0.50   78   28   58  836   0.574     0.736  0.645     622,000
  0.55   72   22   64  842   0.529     0.766  0.626     673,000
  0.60   65   18   71  846   0.478     0.783  0.594     737,000
  0.65   62   15   74  849   0.456     0.805  0.582     762,500
  0.70   55   10   81  854   0.404     0.846  0.547     825,000
  0.75   49    5   87  859   0.360     0.907  0.516     877,500
  0.80   37    4   99  860   0.272     0.902  0.418     996,000
  0.85   33    2  103  862   0.243     0.943  0.386   1,033,000
  0.90   22    1  114  863   0.162     0.957  0.277   1,141,500
  0.95   13    0  123  864   0.096     1.000  0.174   1,230,000
Seuil théorique : 0.130 ; seuil mesuré le moins cher : 0.15
Pour l'adopter : python -m maintai.train --threshold 0.15
```

La prédiction était juste : le seuil le moins cher (0,15) est plus bas que 0,3, et proche du seuil théorique (0,130).

Le seuil 0,15 est mis par défaut dans `maintai/config.py` (`MAINTAI_THRESHOLD`), puis `python -m maintai.train` :
`python -m pytest` donne `17 failed, 116 passed` (capture `04-pytest-sprint1.png`).

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | **348 500** |

**Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?** Le F1 est la moyenne harmonique du rappel et de la
précision : il traite une panne ratée et une fausse alerte comme si elles coûtaient pareil. Ici, une panne ratée coûte
6,7 fois plus cher. Au seuil 0,35, le modèle rate 38 pannes (380 000 DH) pour éviter quelques fausses alertes ; au seuil
0,15, il n'en rate plus que 17 (170 000 DH) et paie 119 fausses alertes (178 500 DH). Le total est 111 000 DH moins cher.

## 3. Sprint 2 : expliquer le modèle

**Prédiction (écrite avant d'exécuter).** D'après la règle de `maintai/dataset.py`
(`0.08·(T−60) + 0.6·(V−3) + 0.03·(charge−60) + 0.00008·(heures−10000)`), en multipliant chaque poids par l'écart-type de
la variable : vibration ≈ 0,6 × 2,1 = 1,27 ; température ≈ 0,08 × 10 = 0,8 ; charge ≈ 0,03 × 23 = 0,69 ;
heures ≈ 0,00008 × 5 770 = 0,46. Ordre attendu : **vibration > température > charge > heures**.

Sortie de `python -m maintai.explain` (capture `06-explain.png`) :

```
Coefficients (effet d'un écart-type sur le logit) : {'temperature_c': 1.37, 'vibration_mm_s': 2.164, 'load_pct': 1.248, 'runtime_hours': 0.718}
Importance par permutation (baisse de l'average precision) : {'temperature_c': 0.171, 'vibration_mm_s': 0.519, 'load_pct': 0.162, 'runtime_hours': 0.055}
Relevé : {'temperature_c': 72.5, 'vibration_mm_s': 6.1, 'load_pct': 85.0, 'runtime_hours': 15000}
  base (relevé moyen) : -3.728
  vibration_mm_s   +3.125
  temperature_c    +1.733
  load_pct         +1.313
  runtime_hours    +0.619
  logit = +3.062  ->  probabilité 0.9553
  le modèle donne : 0.9553
```

**L'ordre est-il le même ?** Oui : coefficients et permutation donnent le même ordre, vibration > température > charge >
heures, et c'est celui que j'attendais en lisant `dataset.py`. La vibration domine nettement (coefficient 2,164 ; elle fait
perdre 0,519 d'average precision quand on la mélange, trois fois plus que la température). Les coefficients sont plus grands
que mes estimations, car le modèle les apprend sur l'échelle du logit avec un bruit de variance 1, mais les proportions sont
les mêmes. Base + contributions = −3,728 + 3,125 + 1,733 + 1,313 + 0,619 = 3,062, et sigmoïde(3,062) = 0,9553, exactement
la probabilité du modèle.

Mes fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    clf = model.named_steps["clf"]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, clf.coef_[0])}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    contrib = {f: float(c) * float(v) for f, c, v in zip(FEATURES, clf.coef_[0], z)}
    base = float(clf.intercept_[0])
    logit = base + sum(contrib.values())
    probabilite = 1 / (1 + math.exp(-logit))
    triees = dict(sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True))
    return {
        "base": round(base, 3),
        "contributions": {f: round(v, 3) for f, v in triees.items()},
        "logit": round(logit, 3),
        "probabilite": round(probabilite, 4),
    }


@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """TP10 : la probabilité, et ce que chaque variable y a contribué."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    e = contributions(predictor.model, reading.model_dump())
    return ExplicationOut(probabilite=e["probabilite"], base=e["base"], contributions=e["contributions"])
```

`python -m pytest` : `10 failed, 123 passed` (capture `05-pytest-sprint2.png`).

Un relevé de mon choix envoyé à `/v1/explain` dans `/docs`, avec l'en-tête `x-api-key` (capture `07-explain-api.png`).
Sans la clé, la même requête rend **401** « Clé API absente ou invalide ».

```
POST /v1/explain   {"temperature_c": 80, "vibration_mm_s": 8.5, "load_pct": 90, "runtime_hours": 18000}
200
{
  "probabilite": 0.9992,
  "base": -3.728,
  "contributions": {
    "vibration_mm_s": 5.554,
    "temperature_c": 2.762,
    "load_pct": 1.58,
    "runtime_hours": 0.991
  }
}
```

Vérification : −3,728 + 5,554 + 2,762 + 1,58 + 0,991 = 7,159, et sigmoïde(7,159) = 0,9992.

**Ce que je dirais au chef d'équipe :** « Cette machine a un risque de panne de 99,9 % selon le modèle, surtout à cause de
sa vibration à 8,5 mm/s, qui pèse deux fois plus que sa température de 80 °C, puis de sa charge et de son usure : il faut la
faire contrôler en priorité, en commençant par les roulements et les fixations. » (Le modèle dit ce qui a fait monter son
score, pas la cause physique de la panne : c'est le technicien qui la trouve.)

## 4. Sprint 3 : tester le comportement, documenter, livrer

Mes tests de `tests/test_comportement.py` :

```python
# Tests de direction : une seule variable augmente, les autres restent celles d'une machine normale.
@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    plus_use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, plus_use) > proba(model, NORMAL)


# Test d'invariance : l'ordre des champs du JSON ne doit pas changer la prédiction.
def test_l_ordre_des_champs_ne_change_rien(model):
    inverse = dict(reversed(list(NORMAL.items())))
    assert list(inverse) != list(NORMAL)              # l'ordre est bien différent
    assert proba(model, inverse) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    tres_usee = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, tres_usee) >= get_settings().threshold
```

Le test fourni `test_qualite_minimale_au_seuil_choisi` passe avec le seuil 0,15 (rappel 0,875 ≥ 0,85 et précision 0,500
≥ 0,45) ; il échouait au seuil 0,3 (rappel 0,750).

Les fichiers de `tests/` classés par niveau :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | `test_data.py`, `test_monitoring.py` (dérive des données) |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | `test_train.py`, `test_comportement.py`, `test_evaluation.py`, `test_explain.py`, `test_tracking.py` |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | `test_api.py`, `test_security.py`, `test_explain_api.py`, `test_assistant_api.py`, `test_monitoring.py` (journal des requêtes) |
| client et interface (le client Python, l'application Streamlit) | `test_client.py`, `test_cli.py`, `test_ui.py` |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | `test_rag.py`, `test_answer.py`, `test_securite_rag.py`, `test_llm.py`, `test_assistant_api.py` |
| livraison (paquet, Docker, CI, fiche du modèle) | `test_package.py`, `test_docker.py`, `test_ci.py`, `test_model_card.py` |

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : **oui**. Elle donne la version 1.0.0, le
seuil utilisé (0,15, le même que `config.py`), les performances face à la baseline, l'ordre des variables, six limites et
l'usage prévu.

`__version__ = "1.0.0"` dans `maintai/__init__.py`, puis `pip install -e .` : `python -m pytest` donne
**`133 passed`** (capture `08-pytest-133.png`).

Le tag `v1.0.0` déclenche la publication de l'image par la CI :
`ghcr.io/sabrineloksairi/maintai:v1.0.0` (onglet *Packages* du compte GitHub).

## 5. Décision : l'ADR 009 « le seuil par le coût »

`docs/adr/009-seuil-par-le-cout.md`, résumé :

- **Coûts retenus :** panne ratée 10 000 DH, fausse alerte 1 500 DH ; coût = FN × 10 000 + FP × 1 500, sur 1 000 relevés de test.
- **Options :** 0,30 (433 000 DH), meilleur F1 0,35 (459 500 DH), le moins cher 0,15 (348 500 DH). Seuil théorique 0,130.
- **Choix : 0,15**, 84 500 DH de moins qu'au seuil 0,3 (−20 %).
- **Ce que ça change pour l'atelier :** environ 238 alertes pour 1 000 relevés au lieu de 164, mais 17 pannes ratées au lieu
  de 34 (deux fois moins). Une alerte sur deux est une fausse alerte : il faut l'expliquer aux techniciens pour qu'ils
  continuent à prendre les alertes au sérieux. Si les coûts changent, on relance `python -m maintai.evaluation`.

## 6. Questions de compréhension

1. **Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?**
   Non. L'exactitude trompe quand la panne est rare (13,6 %) : « jamais de panne » obtient 0,864 sans voir **aucune**
   panne (rappel 0). Au seuil 0,15, le modèle a la même exactitude mais voit 119 pannes sur 136 (rappel 0,875). Il échange
   des pannes ratées contre des fausses alertes, ce que l'exactitude ne voit pas. Les mesures sans seuil le confirment :
   AUC 0,944 et average precision 0,76, contre 0,5 et 0,136 pour une méthode qui ne sait rien.

2. **Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous ?** Que 0,5 n'a rien de
   spécial : il ne serait juste que si une panne ratée et une fausse alerte coûtaient pareil. Au seuil 0,5, le modèle rate
   58 pannes sur 136 (rappel 0,574) et coûte **622 000 DH** pour 1 000 relevés, contre **348 500 DH** au seuil 0,15 : c'est
   273 500 DH de plus, et 41 pannes ratées de plus.

3. **Pourquoi base + contributions = logit ne marcherait-il pas tel quel pour une forêt aléatoire ?** Parce que la régression
   logistique est **additive** sur l'échelle du logit : chaque variable ajoute coefficient × valeur standardisée,
   indépendamment des autres. Une forêt n'a ni coefficients ni intercept. Elle moyenne des arbres faits de seuils et
   d'interactions (l'effet de la vibration dépend de la température), donc l'effet d'une variable n'est pas un nombre fixe.
   Il faut un vrai calcul de valeurs SHAP, qui moyenne la contribution sur les ordres d'ajout des variables (TreeSHAP pour
   les arbres), ou une approximation comme LIME.

4. **Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il
   probablement passé ?** Le code est correct, mais **le modèle a changé** : les tests unitaires vérifient les fonctions, pas
   ce que le modèle a appris. Probablement de nouvelles données (autre version, dérive, erreur d'unité, étiquettes
   différentes) ou d'autres hyperparamètres (forte régularisation, autre type de modèle). Le modèle a alors appris une
   relation différente : la qualité tombe sous le seuil convenu, ou un coefficient change de signe (plus de vibration ferait
   baisser le risque). C'est exactement ce que ces tests doivent attraper avant la mise en production.

## 7. Le rendu Git

- **Branche :** `tp10`, créée depuis `main` ; `origin/main` fusionné dedans (commits du projet LivrAI et de Yasser), sans conflit.
- **Commits :**
  - `3a3b838` TP10 loksairi : starter (avec le `ci.yml` du TP10 à la racine) ;
  - `48673bd` Merge origin/main dans tp10 ;
  - `2e7bef6` TP10 loksairi sprint 1 : seuil choisi par le coût (0,15), ADR 009 ;
  - `0879b79` TP10 loksairi sprint 2 : importance des variables, valeurs SHAP et route /v1/explain ;
  - `50e680d` TP10 loksairi sprint 3 : tests de comportement, fiche du modèle, version 1.0.0 ;
  - puis le commit de ce compte rendu.
- **Pull request :** #21 `tp10` → `main` (https://github.com/Sabrineloksairi/app-intelligente/pull/21), CI verte
  (lint ruff, entraînement, 133 tests, image Docker), fusion par « Create a merge commit » (capture `09-ci-verte.png`).
- **Tags :** `v1.0.0` et `tp10`, posés sur le commit de fusion `a81a67c` après vérification. Le run « ci » du tag
  `v1.0.0` est vert et a publié l'image : `Image publiée : ghcr.io/sabrineloksairi/maintai:v1.0.0`
  (capture `10-image-ghcr.png`).

## 8. Ce qui reste flou

- La calibration : le seuil mesuré (0,15) est proche mais différent du seuil théorique (0,130). Je comprends que les
  probabilités du modèle ne sont pas parfaitement calibrées, mais je n'ai pas encore vérifié leur calibration (courbe de
  fiabilité, `CalibratedClassifierCV`).
- Les coûts de 10 000 DH et 1 500 DH sont donnés par l'énoncé : dans un vrai atelier, il faudrait les estimer avec le chef
  d'atelier, et le seuil changerait avec eux.
- SHAP pour les modèles non linéaires (forêt, boosting) : je connais le principe, mais je ne l'ai pas encore calculé.
