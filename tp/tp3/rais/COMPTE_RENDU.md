# Compte rendu · TP3 : une interface Streamlit pour MaintAI

**Groupe :** …  ·  **Membres :** Yasser Rais  ·  **Date :** 12/11/2026 10:00

## 1. Mise en place (dans `TP/TP3`)

Résultat de `python -m pytest`, lancé dans l'environnement virtuel du projet :

```
============================= test session starts =============================
collected 23 items
tests\test_api.py .......                                                [ 30%]
tests\test_client.py ...                                                 [ 43%]
tests\test_data.py ...                                                   [ 56%]
tests\test_security.py .....                                              [ 78%]
tests\test_train.py ...                                                   [ 91%]
tests\test_ui.py ..                                                       [100%]
======================== 23 passed, 1 warning in 2.88s ========================
```

Les 23 tests passent. Le seul avertissement signale que l'usage de `httpx` par `starlette.testclient` est déprécié ; il n'affecte pas les résultats.

## 2. Lancer Streamlit

Si l'environnement virtuel n'est pas activé, `streamlit run ui/app.py` échoue :

```
streamlit : The term 'streamlit' is not recognized as the name of a cmdlet,
function, script file, or operable program.
```

PowerShell cherche un exécutable `streamlit` dans le `PATH` et n'en trouve pas. En revanche, `python -m streamlit run ui/app.py` fonctionne dès que `python` est celui de l'environnement virtuel : Python charge directement le module `streamlit` installé dans cet environnement, sans passer par le lanceur.

## 3. Sprint 1 : l'onglet « Données »

Le code de `ui/app.py`, des trois indicateurs jusqu'au nuage de points :

```python
c1, c2, c3 = st.columns(3)
c1.metric("Relevés", len(df))
c2.metric("Taux de panne", f"{df.failure.mean():.1%}")
c3.metric("Température moyenne", f"{df.temperature_c.mean():.1f} °C")

variable = st.selectbox("Variable", FEATURES)

tranches = pd.cut(df[variable], bins=10)
taux = df.groupby(tranches, observed=True).failure.mean()
taux.index = [round(t.mid, 1) for t in taux.index]
st.subheader(f"Taux de panne selon {variable}")
st.bar_chart(taux)

st.subheader("Température et vibration")
df_points = df.assign(etat=df.failure.map({0: "Normal", 1: "Panne"}))
st.scatter_chart(df_points, x="temperature_c", y="vibration_mm_s", color="etat")
```

Indicateurs affichés pour `data/sensors.csv` :

| Indicateur | Valeur affichée |
|---|---|
| Relevés | 5000 |
| Taux de panne | 13.6% |
| Température moyenne | 59.8 °C |

Le graphique par tranches de `vibration_mm_s` montre que le risque de panne augmente fortement avec la vibration : il passe d'environ 2,0 % dans la première tranche à 9,8 %, 32,3 %, 66,4 % et 83,6 %, puis atteint 100 % dans les tranches les plus hautes.

En ajoutant `print("relance")` au début de `ui/app.py`, on voit le message s'afficher dans le terminal à chaque mouvement d'un curseur. Streamlit relance donc tout le script, du début à la fin, à chaque interaction.

C'est pour cela que `charger` est décorée par `@st.cache_data` : le résultat est gardé en mémoire et le CSV n'est pas relu à chaque relance. Le cache dépend des arguments (ici le chemin du fichier) et du code de la fonction : si l'un des deux change, la fonction est réexécutée.

## 4. Sprint 2 : l'onglet « Prédiction »

La méthode `predict` de `maintai/client.py` :

```python
def predict(self, reading: dict) -> dict:
    headers = {"X-API-Key": self.api_key} if self.api_key else {}
    r = self.http.post("/v1/predict", json=reading, headers=headers)
    if r.status_code != 200:
        raise APIError(r.status_code, r.json().get("detail"))
    return r.json()
```

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
======================== 23 passed, 1 warning in 2.88s ========================
```

Essais avec l'API lancée et le modèle chargé :

| Essai | Ce qu'affiche Streamlit |
|---|---|
| valeurs par défaut, bonne clé | `Probabilité de panne : 95 %`, puis `ALERTE : risque de panne (seuil 30%).` |
| valeurs par défaut, fausse clé | avertissement `L'API a refusé la requête (code 401) : Clé API absente ou invalide` |
| API arrêtée (Ctrl+C dans le terminal d'uvicorn) | erreur `API injoignable : vérifiez l'URL et que uvicorn est lancé.` |

Le port 8501 de Streamlit ne figure pas dans `MAINTAI_CORS_ORIGINS`, et pourtant la prédiction fonctionne. La raison : ce n'est pas le navigateur qui appelle l'API, mais le processus Python de Streamlit, via `httpx`. Or CORS est une règle appliquée uniquement par les navigateurs aux requêtes JavaScript entre origines différentes.

## 5. Questions de compréhension

1. Dans la page web du TP2, c'est le navigateur qui envoie la requête à l'API, par le `fetch` du JavaScript. Avec Streamlit, c'est le serveur Python de Streamlit qui l'envoie, par `MaintaiClient`.
2. Les tests de `test_client.py` passent le `TestClient` de FastAPI à `MaintaiClient`. Les requêtes sont donc traitées en mémoire par l'application, sans qu'aucun serveur `uvicorn` ne soit démarré.
3. Pour une démonstration devant un client, Streamlit est le plus adapté : l'interface se construit vite et les graphiques sont fournis. Pour l'outil d'un technicien, je garderais aussi Streamlit dans le cadre de ce TP, puisqu'il réunit sur une même page les curseurs, l'exploration des données et la prédiction. Une page HTML/JavaScript deviendrait préférable si l'interface devait être très légère, très personnalisée, ou déployée sans Python.

## 6. Le rendu Git

- Lien de la pull request : …
- Le tag `tp3` existe sur GitHub : oui / non
- `git status` avant le commit : … (le `.gitignore` exclut `.env`, `data/*.csv` et `models/`)

## 7. Ce qui reste flou

- Je n'ai pas conservé la sortie de `pytest` obtenue juste après la mise en place ; celle ci-dessus correspond à l'état final, où les 23 tests passent.
- L'avertissement de dépréciation lié à `starlette.testclient` : faut-il le corriger lors d'une prochaine mise à jour des dépendances ?
