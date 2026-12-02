# Compte rendu · TP2 : tester, sécuriser et appeler l'API MaintAI

**RÉALISÉ PAR :** Yasser Rais  ·  **Date :** 05/11/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP2.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Activité 1 : casser son API (dans `TP/TP1`)

Les cinq requêtes envoyées, avec le code **attendu** puis le code **reçu** dans `/docs` :

| Requête | Ce qui ne va pas | Code prévu | Code obtenu |
|---|---|---|---|
| 1 | champ manquant : `load_pct` absent | 422 | 422 |
| 2 | valeur absurde : `load_pct` = 250 | 422 | 422 |
| 3 | texte au lieu d'un nombre : `temperature_c` = `"chaud"` | 422 | 422 |
| 4 | champ en trop : `"couleur": "rouge"` | 422 | 422 |
| 5 | mauvaise route : `POST /v1/predicte` | 404 | 404 |

Une de vos prévisions était-elle fausse ? Laquelle, et pourquoi ?

Toutes mes prévisions se sont vérifiées, mais deux cas auraient pu me tromper. Pour le cas 3, si l'on envoie une chaîne qui contient un nombre, comme `"72.5"`, Pydantic la convertit et l'API répond **200**, pas 422 : il faut un texte qui ne soit pas un nombre, comme `"chaud"`. Pour le cas 5, un `GET` sur la bonne adresse `/v1/predict` renvoie **405** (méthode non autorisée) ; on n'obtient 404 qu'avec une adresse qui n'existe pas.

Dernière ligne de `python -m pytest` avec `tests/test_casser.py` (dans `TP/TP1`) :

```
======================== 19 passed, 1 warning in 1.71s =========================
```

À quoi sert `@pytest.mark.parametrize` ? Combien de tests pytest compte-t-il pour votre fonction, et pourquoi ?

Ce décorateur évite de recopier le même test : on écrit la fonction une fois et pytest l'exécute pour chaque cas de la liste. Ici, `test_requete_refusee` donne donc **5 tests**, autant que de cas dans `CAS_REFUSES`. Chaque cas est lancé séparément : un échec n'empêche pas les autres de tourner, et le rapport indique précisément quel cas a échoué.

## 2. ruff

Sortie de `ruff check .` dans `TP/TP1` :

```
demofastapi.py:1:1: I001 [*] Import block is un-sorted or un-formatted
maintai/api/schemas.py:21:5: PIE790 [*] Unnecessary `pass` statement
maintai/train.py:58:36: UP017 [*] Use `datetime.UTC` alias
Found 3 errors.
[*] 3 fixable with `--fix`.
```

Quelle différence entre `ruff check .` et `python -m pytest` ? Que vérifie chacun ?

`ruff` est un **linter** : il analyse le code source **sans le lancer** et signale ce qui relève du style ou de la qualité (ordre des imports, `pass` superflu, écriture dépréciée). `pytest`, lui, **exécute** le code à travers les tests et contrôle son **comportement** : codes HTTP, valeurs renvoyées. Les deux sont complémentaires : un code peut réussir tous les tests tout en étant mal écrit, et inversement. Les trois remarques ci-dessus disparaissent avec `ruff check . --fix`.

## 3. Mise en place du TP2 (dans `TP/TP2`)

Dernière ligne de `python -m pytest` juste après la mise en place :

```
======================== 2 failed, 16 passed, 1 warning in 1.41s ========================
```

Quels sont les deux tests qui échouent, et que reçoivent-ils au lieu de 401 ?

Les deux échecs viennent de `tests/test_security.py` : `test_missing_key_is_rejected` (aucune clé envoyée) et `test_wrong_key_is_rejected` (clé `"wrong"`). Tous deux reçoivent **200** au lieu de 401 : à ce stade, l'API n'a aucune protection et accepte n'importe quelle requête.

## 4. La clé API (sprint 1)

Votre fonction `require_api_key()` (`maintai/api/security.py`) :

```python
def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Refuse la requête si la clé est absente ou fausse."""
    settings = get_settings()
    if not settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Clé API non configurée",
        )

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API requise",
        )

    if not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API incorrecte",
        )
```

Votre ligne `router = ...` dans `maintai/api/main.py` :

```python
router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])
```

Après avoir écrit `security.py` seul (sans toucher au router), combien de tests échouent ? Pourquoi ?

Les **2 mêmes tests** échouent toujours et reçoivent encore 200. Écrire la fonction ne suffit pas : FastAPI ne l'appelle que si elle est déclarée comme dépendance. Tant que le router n'a pas `dependencies=[Depends(require_api_key)]`, la vérification n'a jamais lieu.

Dernière ligne de `python -m pytest` à la fin du sprint 1 :

```
======================== 18 passed, 1 warning in 1.36s ========================
```

Lancez `uvicorn maintai.api.main:app --reload --env-file .env`, puis envoyez ces requêtes (avec `/docs` ou `curl.exe`) :

| Requête | Code obtenu | Réponse (le corps JSON) |
|---|---|---|
| `GET /health`, sans clé | 200 | `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict`, relevé normal, sans clé | 401 | `{"detail":"Clé API requise"}` |
| `POST /v1/predict`, relevé normal, fausse clé | 401 | `{"detail":"Clé API incorrecte"}` |
| `POST /v1/predict`, relevé normal, bonne clé | 200 | `{"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-11-05T11:34:10Z"}` |
| `POST /v1/predict`, 500 °C, sans clé | 401 | `{"detail":"Clé API requise"}` |
| `POST /v1/predict`, 500 °C, bonne clé | 422 | `{"detail":[{"type":"less_than_equal","loc":["body","temperature_c"],"msg":"Input should be less than or equal to 150","input":500,"ctx":{"le":150.0}}]}` |

500 °C sans clé et 500 °C avec la clé ne donnent pas le même code. Pourquoi ?

L'ordre des contrôles explique la différence : la clé est vérifiée **avant** le contenu de la requête. Sans clé, la requête est rejetée tout de suite (401) et la température n'est jamais examinée. Avec la bonne clé, l'authentification passe, puis Pydantic valide le corps et rejette 500 °C, qui dépasse la limite de 150 (422). Le 401 concerne l'identité de l'appelant ; le 422, la validité de ce qu'il envoie.

Relancez uvicorn **sans** `--env-file .env` et envoyez un relevé avec votre clé. Quel code obtenez-vous, et pourquoi ce n'est pas 401 ?

La réponse est **500** avec `{"detail":"Clé API non configurée"}`. Sans `--env-file`, le serveur ne connaît pas `MAINTAI_API_KEY`, donc `get_settings().api_key` vaut `None`. Le problème ne vient pas du client mais de la configuration du serveur : c'est donc une erreur 5xx, alors qu'un 401 signalerait une faute du client. Dans cet état, le serveur refuse toutes les requêtes, même avec la bonne clé, ce qui est plus sûr que de laisser l'API ouverte.

## 5. La page web (sprint 2)

Votre code `fetch` (le contenu du `addEventListener` dans `web/index.html`) :

```javascript
const reading = Object.fromEntries(FEATURES.map(f => [f, Number(document.getElementById(f).value)]));
const base = document.getElementById("url").value.replace(/\/$/, "");
const key = document.getElementById("key").value;
try {
  const r = await fetch(base + "/v1/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-API-Key": key },
    body: JSON.stringify(reading),
  });
  if (r.ok) {
    const data = await r.json();
    const pct = (data.failure_probability * 100).toFixed(1);
    show(data.alert ? "alert" : "ok",
      (data.alert ? "ALERTE : " : "OK : ") + "probabilité de panne " + pct + " %");
  } else if (r.status === 401) {
    show("err", "Clé API refusée (401)");
  } else if (r.status === 422) {
    show("err", "Valeurs refusées (422) : vérifiez les bornes");
  } else {
    show("err", "Erreur du serveur (" + r.status + ")");
  }
} catch (e) {
  show("err", "Impossible de joindre l'API : serveur éteint ou requête bloquée (CORS)");
}
```

Ce qu'affiche la page (servie sur le port 5500) :

| Essai | Ce qu'affiche la page |
|---|---|
| relevé normal, bonne clé | `ALERTE : probabilité de panne 94.8 %` (valeurs par défaut de la page : 72 °C, 6 mm/s, 85 %, 15000 h) |
| 500 °C, bonne clé | `Valeurs refusées (422) : vérifiez les bornes` |
| relevé normal, fausse clé | `Clé API refusée (401)` |

**Expérience CORS.** Servez la page sur le port 5501. Que dit la page, et que dit la console (F12) ?

La page indique `Impossible de joindre l'API : serveur éteint ou requête bloquée (CORS)`. Dans la console, le navigateur affiche un message proche de : `Access to fetch at 'http://localhost:8000/v1/predict' from origin 'http://localhost:5501' has been blocked by CORS policy: ... No 'Access-Control-Allow-Origin' header is present on the requested resource` (la formulation dépend du navigateur). Seules les origines listées dans `MAINTAI_CORS_ORIGINS` sont autorisées, c'est-à-dire le port 5500. À la requête de pré-vérification (`OPTIONS`) envoyée depuis 5501, le serveur répond `400 Disallowed CORS origin` sans renvoyer l'en-tête `Access-Control-Allow-Origin`.

Pourquoi `curl.exe` obtient-il une réponse alors que la page du port 5501 est bloquée ?

C'est le **navigateur** qui applique CORS, pas le serveur. Le serveur traite bien la requête (un `POST` valide reçoit 200, même avec `Origin: http://localhost:5501`), mais le navigateur ne laisse pas la page lire la réponse si l'en-tête `Access-Control-Allow-Origin` ne l'autorise pas. `curl.exe` n'étant pas un navigateur, il ne fait aucune vérification CORS et affiche la réponse telle quelle.

## 6. Les tests de l'activité 1 dans le TP2

Copiez `test_casser.py` dans `TP/TP2/tests`. Sans `headers=HEADERS`, combien de tests échouent, et avec quel code ? Lequel des cinq cas passe quand même, et pourquoi ?

**4 des 5 tests** échouent avec **401** au lieu de 422 : comme aucune clé n'est envoyée et que la clé est contrôlée en premier, la validation n'est jamais atteinte. Seul le cas **« mauvaise route »** réussit : `/v1/predicte` n'existe pas, FastAPI répond 404 directement, sans passer par le router protégé ni par sa dépendance.

Dernière ligne de `python -m pytest` avec `headers=HEADERS` :

```
======================== 23 passed, 1 warning in 1.41s ========================
```

## 7. Questions de compréhension

1. Quelle différence entre 401 et 422 ? Et entre 401 et 403 ?
   Un **401** veut dire que l'appelant n'est pas authentifié : sa clé manque ou est fausse. Un **422** veut dire que l'appelant est accepté mais que sa requête est invalide (champ absent, 500 °C). Un **403** s'applique quand l'appelant est identifié mais n'a pas le droit d'accéder à la ressource ; avec un **401**, son identité n'est même pas établie.
2. Pourquoi la clé n'est-elle ni dans le code ni dans Git ? Que contiennent `.env` et `.env.example`, et lequel est commité ?
   Git garde tout l'historique et le dépôt est partagé : une clé commitée reste lisible par tous ceux qui y ont accès, même si on la supprime ensuite. `.env` contient la vraie clé (`MAINTAI_API_KEY`) et les origines CORS ; il figure dans `.gitignore` et **n'est pas** commité. `.env.example` reprend les mêmes variables avec des valeurs fictives : c'est lui qu'on commite, pour indiquer quoi configurer.
3. Pourquoi la clé voyage-t-elle dans un en-tête et pas dans l'URL ?
   Une URL se retrouve dans l'historique du navigateur, dans les journaux des serveurs et des proxys, et parfois dans l'en-tête `Referer`. Les en-têtes ne sont pas conservés de cette manière : la clé y est beaucoup moins exposée.
4. Que fait `secrets.compare_digest` de plus qu'un simple `==` ?
   Il compare les deux chaînes en **temps constant**, quel que soit l'endroit où elles diffèrent. Un `==` s'arrête au premier caractère différent ; en mesurant le temps de réponse, un attaquant pourrait alors deviner la clé caractère par caractère (attaque temporelle).
5. Qu'est-ce qu'une « origine » ? `http://localhost:5500` et `http://localhost:8000` sont-elles la même origine ?
   Une origine est définie par trois éléments : **schéma, hôte et port**. Ces deux adresses ont des ports différents (5500 et 8000), ce sont donc deux origines distinctes, et le navigateur applique les règles CORS entre la page et l'API.
