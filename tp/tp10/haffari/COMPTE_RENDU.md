# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** G1 5IA (EMSI Moulay Youssef)  ·  **Membre :** Aya Haffari  ·  **Date :** 24/12/2026

> Dossier `tp/tp10/haffari/` du dépôt du groupe, branche `tp10-haffari`. Mesures faites sous Linux avec Python 3.11 et les versions de `requirements.txt`.

---

## 1. Mise en place

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
27 failed, 106 passed, 4 warnings in 16.35s
```

Ensuite : `17 failed, 116 passed` après le sprint 1, `10 failed, 123 passed` après le sprint 2, `133 passed` après le sprint 3.

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Je n'ai pas écrit de prédiction avant d'exécuter. Le raisonnement qu'on pouvait faire sans les mesures : **plus bas que 0,3**. Une panne ratée coûte 6,7 fois plus qu'une fausse alerte, donc il vaut mieux alerter même quand la probabilité est faible. Le calcul théorique donne 1 500 / (1 500 + 10 000) = 0,13.

**Mesure :** 0,15, donc plus bas que 0,3 et proche du seuil théorique.

Mes fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    m = {"vp": 0, "fp": 0, "fn": 0, "vn": 0}
    for y, p in zip(y_vrai, proba, strict=True):
        alerte = p >= seuil
        if alerte and y == 1:
            m["vp"] += 1
        elif alerte:
            m["fp"] += 1            # fausse alerte
        elif y == 1:
            m["fn"] += 1            # panne ratée
        else:
            m["vn"] += 1
    return m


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

Sortie de `python -m maintai.evaluation` :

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

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

**Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?** Le F1 compte une panne ratée et une fausse alerte comme si elles coûtaient pareil. Ici, une panne ratée coûte 10 000 DH et une fausse alerte 1 500 DH, soit 6,7 fois moins. De 0,35 à 0,15, on ajoute 66 fausses alertes (99 000 DH) mais on évite 21 pannes ratées (210 000 DH) : on gagne 111 000 DH, même si le F1 baisse de 0,683 à 0,636.

## 3. Sprint 2 : expliquer le modèle

**Prédiction.** Je n'ai pas écrit de prédiction avant d'exécuter. La règle de `maintai/dataset.py` permettait de trouver l'ordre : il faut multiplier chaque coefficient par l'écart-type de sa variable. Le calcul est dans le tableau plus bas, et il donne **vibration, température, charge, heures**.

Sortie de `python -m maintai.explain` :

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

**L'ordre des variables est-il le même ? Est-il celui attendu en lisant `maintai/dataset.py` ?** Oui, les deux méthodes donnent vibration, température, charge, heures. La température et la charge sont presque à égalité par permutation (0,171 et 0,162). C'est aussi l'ordre de la règle qui fabrique les données, à condition de multiplier chaque coefficient par l'écart-type de sa variable :

| Variable | Coefficient de la règle × écart-type | Effet |
|---|---|---|
| vibration | 0,6 × 2,14 | 1,28 |
| température | 0,08 × 9,99 | 0,80 |
| charge | 0,03 × 23,42 | 0,70 |
| heures | 0,00008 × 5 786 | 0,46 |

Les coefficients bruts seraient trompeurs : celui des heures paraît minuscule (0,00008) parce que les heures vont jusqu'à 20 000.

Mes fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    coefs = model.named_steps["clf"].coef_[0]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, coefs, strict=True)}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]      # le relevé standardisé
    parts = {f: float(c * v) for f, c, v in zip(FEATURES, clf.coef_[0], z, strict=True)}
    base = float(clf.intercept_[0])
    logit = base + sum(parts.values())
    triees = sorted(parts.items(), key=lambda fv: abs(fv[1]), reverse=True)
    return {
        "base": round(base, 3),
        "contributions": {f: round(v, 3) for f, v in triees},
        "logit": round(logit, 3),
        "probabilite": round(1 / (1 + math.exp(-logit)), 4),       # calculée avant l'arrondi du logit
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

Un relevé envoyé à `POST /v1/explain`, et la réponse :

```
{"temperature_c": 66, "vibration_mm_s": 5.2, "load_pct": 45, "runtime_hours": 12000}

{"probabilite":0.2237,"base":-3.728,"contributions":{"vibration_mm_s":2.214,"temperature_c":0.842,"load_pct":-0.819,"runtime_hours":0.246}}
```

![Réponse de /v1/explain dans /docs](captures/02_explain_reponse.png)

`/v1/predict` rend la même probabilité (0,2237) et `"alert": true`. Avec l'ancien seuil de 0,30, cette machine n'aurait pas été signalée.

**Ce que je dirais au chef d'équipe :** « Le modèle estime à 22 % le risque de panne de cette machine, surtout à cause de sa vibration, plus forte que la moyenne ; sa charge assez faible réduit un peu le risque. Contrôlez d'abord la vibration. »

## 4. Sprint 3 : tester le comportement, documenter, livrer

Mes tests de `tests/test_comportement.py` :

```python
@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    # Une seule variable augmente, les trois autres ne bougent pas : la probabilité doit monter
    plus_use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, plus_use) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    a_l_envers = dict(reversed(list(NORMAL.items())))
    assert list(a_l_envers) != list(NORMAL)
    assert proba(model, a_l_envers) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    usee = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, usee) >= get_settings().threshold
```

Les fichiers de `tests/` par niveau :

| Niveau | Fichiers |
|---|---|
| données | `test_data.py`, `test_monitoring.py` (dérive) |
| modèle | `test_train.py`, `test_tracking.py`, `test_evaluation.py`, `test_explain.py`, `test_comportement.py` |
| API | `test_api.py`, `test_security.py`, `test_explain_api.py`, `test_assistant_api.py`, `test_monitoring.py` (journal, compteurs) |
| client et interface | `test_client.py`, `test_ui.py`, `test_cli.py` |
| RAG et LLM | `test_llm.py`, `test_rag.py`, `test_answer.py`, `test_securite_rag.py`, `test_assistant_api.py` |
| livraison | `test_package.py`, `test_docker.py`, `test_ci.py`, `test_model_card.py` |

`conftest.py` ne contient pas de tests : il prépare le modèle entraîné et le client utilisés par les autres fichiers.

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : **oui**.

La page `/docs` affiche la version 1.0.0 et la nouvelle route `/v1/explain` :

![Page /docs, version 1.0.0](captures/01_docs_version_1.0.0.png)

Le tag et l'image publiée sur `ghcr.io` : dans le dépôt du groupe, `v1.0.0` est le tag de Sabrine. Le mien s'appelle `v1.0.0-haffari` ; il publie l'image `ghcr.io/sabrineloksairi/maintai-haffari-tp10:v1.0.0-haffari` avec le workflow `ci-haffari-tp10`.

## 5. Décision : l'ADR 009 « le seuil par le coût »

Voir `docs/adr/009-seuil-par-le-cout.md`. Seuil retenu : **0,15**. Sur 1 000 relevés, l'atelier reçoit 238 alertes au lieu de 164, les pannes ratées passent de 34 à 17, et le coût baisse de 433 000 à 348 500 DH.

## 6. Questions de compréhension

1. **Exactitude de 0,864, comme la méthode qui ne prédit jamais de panne : le modèle est-il inutile ?** Non. L'exactitude compte toutes les erreurs de la même façon, et 86,4 % des machines de test sont saines. Au seuil 0,15, le modèle voit 119 pannes sur 136 ; l'autre méthode n'en voit aucune. En coût : 348 500 DH contre 1 360 000 DH (136 × 10 000).
2. **Le seuil 0,5 « parce que c'est le milieu » ?** Le milieu n'est le bon choix que si les deux erreurs coûtent pareil. À 0,5, on rate 58 pannes sur 136 et le coût est de 622 000 DH, contre 17 pannes ratées et 348 500 DH à 0,15 : 273 500 DH de plus.
3. **Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?** Une forêt n'a ni coefficients ni intercept : elle fait la moyenne de nombreux arbres, et l'effet d'une variable y dépend de la valeur des autres. « Coefficient × valeur standardisée » n'existe donc pas. Il faut une autre méthode, comme TreeSHAP, qui répartit la prédiction en tenant compte de ces interactions.
4. **Un test de comportement échoue après un nouvel entraînement, alors que les tests unitaires passent.** Le code marche toujours, mais le modèle a appris autre chose. La cause la plus probable est un changement dans les données d'entraînement : relevés faussés, unité modifiée, colonnes ou étiquettes inversées, ou trop peu de pannes. Il faut comparer les données à celles de l'ancien entraînement avant de livrer.

## 7. Le rendu Git

- Dépôt du groupe, dossier `tp/tp10/haffari/`, workflow `ci-haffari-tp10.yml`, branche `tp10-haffari`.
- Commits : starter, puis un commit par sprint, puis le compte rendu.
- Pull request : https://github.com/Sabrineloksairi/app-intelligente/pull/19
- CI : verte sur le commit `faa253f`, 10 vérifications sur 10 (dont `ci-haffari-tp10/test`, avec ses 133 tests, et `ci-haffari-tp10/image`).
- Tag : `v1.0.0-haffari` (voir la section 4).

![Pull request #19 : toutes les vérifications sont vertes](captures/03_ci_verte.png)

## 8. Ce qui reste flou

- **Le choix du seuil sur le jeu de test.** On a choisi 0,15 et mesuré son coût sur les mêmes 1 000 relevés. Faudrait-il un troisième jeu de données, réservé au choix du seuil ? Le seuil resterait-il 0,15 avec une autre graine ?
- **Les coûts.** 10 000 DH et 1 500 DH sont donnés par l'énoncé. Dans un vrai atelier, comment les estimer, et que faire si une panne ne coûte pas la même chose sur toutes les machines ?
- **Trop de fausses alertes.** Une alerte sur deux est fausse. Le calcul du coût ne compte pas le risque que les équipes finissent par ne plus les regarder.
