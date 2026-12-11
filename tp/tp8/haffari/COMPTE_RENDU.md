# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** G1 5IA  ·  **Membres :** Aya Haffari  ·  **Date :** 10/12/2026

> Dépôt personnel : https://github.com/eyahaf2/maintai-tp8 (dossier `TP/TP8`). Dépôt du groupe : `tp/tp8/haffari/`.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    1 second ago
qwen2.5:1.5b            65ec06548149    986 MB    5 minutes ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code (copie propre du dossier de départ) :

```
16 failed, 57 passed, 6 warnings in 44.55s
```

Les 16 échecs sont exactement ceux de `tests/test_llm.py` et `tests/test_rag.py` (`NotImplementedError`) : les sprints 1 et 2 ne sont pas écrits. Après les sprints :

```
73 passed, 6 warnings in 42.08s
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : **0 sur 5** (sans contrainte, `qwen2.5:1.5b` entoure son JSON de ```json ... ``` ; `Incident.model_validate_json` ne comprend pas ces accents graves, et le deuxième essai aura le même défaut).  ·  Avec : **5 sur 5** (le schéma impose à Ollama de n'écrire que les champs et les valeurs autorisés), mais « valide » ne veut pas dire « juste ».

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def nettoyer(brut: str) -> str:
    """Enlève les ```json ... ``` dont le modèle entoure parfois son JSON."""
    texte = brut.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", texte, flags=re.DOTALL)
    return m.group(1) if m else texte

def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    erreur = None
    for _ in range(2):                                     # au plus deux essais
        if erreur is None:
            texte = consigne
        else:                                              # 2e essai : on montre l'erreur au modèle
            texte = f"{consigne}\n\nRéponse invalide : {erreur}\nCorrigez-la et répondez uniquement en JSON."
        brut = llm(texte)                                  # 1. envoyer la consigne
        try:
            return Incident.model_validate_json(brut)      # 2. lire ET vérifier
        except ValidationError as e:                       # 3. garder l'erreur pour le 2e essai
            erreur = str(e)
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de l'extraction (`exos/ex1.py`, qui appelle `extraire_incident` avec `ollama_incident`, comme `python -m maintai.llm`) pour deux des cinq messages, et le temps de réponse (le premier appel, plus lent, charge le modèle en mémoire ; les autres durent environ 10 s) :

```
1. la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin
   -> {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}  (39.0 s)
4. convoyeur 4 à l'arrêt complet, la ligne est bloquée
   -> {"machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null}  (10.8 s)
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

Le message : « pompe P7 un peu chaude (62 degrés) mais tourne normalement ».
La réponse : `{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}`.
Ce qui est faux : le formulaire est **valide** (il respecte toutes les règles du schéma), mais le symptôme devrait être `surchauffe` (la pompe est chaude, 62 degrés) et l'urgence 1 (« tourne normalement »). Le schéma garantit la **forme** de la réponse, pas sa **justesse** : sur les 5 messages, 16 champs sur 20 sont justes (voir `EXERCICES.md`, exercice 1).

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

**hit@3 : 150 mots** (un grand morceau a plus de chances de contenir la phrase de la réponse, et il suffit que le bon document soit dans les 3 premiers). **hit@1 : 30 mots** (un petit morceau parle d'un seul sujet, donc il ressemble plus à la question ; un morceau de 150 mots mélange plusieurs sujets et sa ressemblance est diluée).

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    if not mots:
        return []
    pas = taille - chevauchement                           # de combien de mots on avance
    morceaux = []
    debut = 0
    while True:
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):                    # ce morceau atteint le dernier mot
            break
        debut += pas
    return morceaux

def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]                   # 1. le vecteur de la question, de longueur 1
    scores = index.vecteurs @ q                            # 2. un cosinus par morceau, d'un coup
    ordre = np.argsort(scores)[::-1][:k]                   # 3. les k plus grands, du plus grand au plus petit
    return [                                               # 4. source, texte et score arrondi
        {"source": index.morceaux[i]["source"], "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in ordre
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

```
===== 150 mots, chevauchement 30 =====
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 105 s
hit@1 = 0.67 (10/15 questions)
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?

===== 30 mots, chevauchement 8 =====
111 morceaux de 30 mots (chevauchement 8), vecteurs de 1024 nombres, 116 s
hit@1 = 0.53 (8/15 questions)
hit@3 = 0.73 (11/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?

===== 60 mots, chevauchement 15 =====
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 109 s
hit@1 = 0.60 (9/15 questions)
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 8 | 111 | 116 | 0,53 | 0,73 |
| 60, 15 | 55 | 109 | 0,60 | 0,87 |
| 150, 30 | 22 | 105 | 0,67 | 0,87 |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

La question « Le moteur de la presse est brûlant, faut-il l'arrêter ? » est ratée à k=3 pour 30 et 60 mots. Elle devrait ramener `procedure_surchauffe.md`. Avec l'index de 60 mots, la recherche rend à la place `rapport_incident_2024_03.md` (0,599), `notice_compresseur.md` (0,586) et `notice_convoyeur.md` (0,558). Selon moi, le technicien dit « brûlant » alors que le document dit « surchauffe » : ces deux mots ne se ressemblent pas. La recherche s'accroche aux autres mots de la question (presse, moteur, arrêter), présents dans d'autres documents. Les trois scores sont très proches : aucun morceau ne se détache.

**Mes prédictions, comparées aux mesures.** hit@3 meilleur à 150 mots : **juste** (0,87 contre 0,73 pour 30 mots). hit@1 meilleur à 30 mots : **fausse** : 30 mots a le *pire* hit@1 (0,53) et 150 mots le meilleur (0,67). Un petit morceau coupe souvent la phrase de la réponse et ne dit plus de quel document il vient ; `est_trouve` exige de retrouver la réponse dans le morceau.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` (rempli avec les mesures de la partie 3 et de l'exercice 5). Les exercices 1 à 8 sont dans `EXERCICES.md`.

## 5. Questions de compréhension

1. **Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?**
   Parce que le LLM est une simple fonction (texte vers texte) : on peut lui donner le vrai `ollama_incident` en service, ou un faux LLM dans les tests. Sans ce paramètre, `extraire_incident` appellerait toujours Ollama. Or la machine de la CI de GitHub n'a ni Ollama ni les modèles (3,6 Go), et elle n'a pas non plus de réseau vers mon PC : les tests échoueraient, ou seraient très lents et jamais identiques d'un run à l'autre.

2. **Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?**
   Non. Il prouve que **mon code** renvoie l'erreur une fois et accepte la correction, parce que le faux LLM est programmé pour répondre faux puis juste. Il ne dit rien sur la capacité d'un vrai modèle à se corriger : seule une mesure avec Ollama le montrerait.

3. **Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?**
   Chaque modèle d'embedding a son propre « espace » : les mêmes mots donnent des nombres différents, et même un nombre de dimensions différent. Comparer le vecteur d'une question d'un modèle A avec les vecteurs d'index du modèle B n'a aucun sens : les cosinus ne mesureraient plus la proximité de sens.

4. **Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?**
   On ne peut pas le dire seul : le score n'a de sens que **par comparaison** avec les autres morceaux pour la même question. Un 0,40 qui arrive premier, loin devant les suivants, est une bonne réponse. Le même 0,40 à côté de plusieurs morceaux à 0,39 est un hasard. Cela dépend aussi du modèle d'embedding et de la longueur des textes.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :

- Dépôt : https://github.com/eyahaf2/maintai-tp8
- Pull request des sprints 1 et 2 : https://github.com/eyahaf2/maintai-tp8/pull/1 (CI verte : `ci/test` en 1 min 30, `ci/image` en 57 s)
- Branche `exos` : pull request #2 (https://github.com/eyahaf2/maintai-tp8/pull/2), fusionnée dans `sprints` ; PR #1 (sprints) fusionnée dans `main` ; tag `tp8`. CI verte à chaque fois.
- Dépôt du groupe : dossier `tp/tp8/haffari/` et workflow `ci-haffari-tp8.yml`, pull request #13 (https://github.com/Sabrineloksairi/app-intelligente/pull/13), CI verte (`ci-haffari-tp8/test` et `ci-haffari-tp8/image`).

## 7. Ce qui reste flou

- Pourquoi le petit modèle `qwen2.5:1.5b` choisit « autre » pour une pompe à 62 degrés alors que `surchauffe` existe dans la liste, et pourquoi il invente des symptômes dans une liste (exercice 4).
- L'exercice 8 (serveur de la classe) n'est pas fait : il demande deux PC et je n'avais qu'un seul ordinateur ; j'ai répondu aux questions (a) et (c) par le raisonnement.
- Pourquoi, avec k=3 et 150 mots, une simple recherche par les mots (0,93) fait mieux que les embeddings (0,87) : il faudrait plus de 15 questions pour savoir si l'écart est réel.
