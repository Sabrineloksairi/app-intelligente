# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais  ·  **Membre :** Sabrine Loksairi

**Date :** jeudi 10/12/2026  ·  **Heure :** de 21h20 à 23h55

> Travail individuel : mon projet est dans `tp/tp8/loksairi`, et `.github/workflows/ci.yml` (à la racine du dépôt) pointe sur ce dossier (`working-directory: tp/tp8/loksairi`).
> Ollama tourne sur mon portable (installé ce soir, version 0.40.21) : les tests n'en ont pas besoin, seules les mesures l'utilisent.

---

## 1. Mise en place (dans `tp/tp8/loksairi`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    17 seconds ago
qwen2.5:1.5b            65ec06548149    986 MB    8 minutes ago
```

Premier essai (`ollama run qwen2.5:1.5b "Réponds en une phrase : à quoi sert un capteur de vibration sur une machine ?"`) : « Un capteur de vibration aide à surveiller la santé physique de la machine en détectant les changements dans ses vibrations. »

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
===== 16 failed, 57 passed, 4 warnings in 90.04s (0:01:30) ======
```

Les 16 échecs : 8 dans `tests/test_llm.py` (sprint 1) et 8 dans `tests/test_rag.py` (sprint 2). Les 6 tests de `test_ci.py` passent : le `ci.yml` de la racine est bien celui du TP8, avec le chemin `tp/tp8/loksairi`. Le `requirements.txt` du TP8 étant identique à celui du TP7, j'ai réutilisé l'environnement Python du TP7 (`pip install -e .` a remplacé maintai 0.5.1 par 0.6.0).

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 1 sur 5  ·  Avec : 5 sur 5

(Résultat mesuré plus bas : 0 sur 5 sans, 5 sur 5 avec. J'avais sous-estimé les erreurs sans schéma.)

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    # une seule valeur parmi six : toute autre chaîne est refusée
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    # 1 = peut attendre, 2 = à traiter dans la journée, 3 = tout de suite
    urgence: int = Field(ge=1, le=3)
    # une température réaliste en °C, ou rien si le message n'en donne pas
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for _ in range(2):                                   # au plus deux essais
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)    # lit ET vérifie le formulaire
        except ValidationError as err:
            # seconde chance : on renvoie la consigne avec la première erreur trouvée par Pydantic
            consigne += f"\n\nRéponse invalide : {err.errors()[0]['msg']}. Corrige et réponds en JSON."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

`python -m pytest tests/test_llm.py` : `10 passed in 0.68s` (capture `captures/01_test_llm_10_passed.png`).

Sortie de `python -m maintai.llm "..."` pour les messages, et le temps de réponse :

Pour mesurer les 5 messages d'un coup, j'ai écrit `mesure_llm.py` : chaque message est envoyé une fois **sans** schéma (`ollama(consigne)`), une fois **avec** (`ollama_incident`), puis passé dans `extraire_incident` ; le script chronomètre chaque appel et dit si Pydantic accepte la réponse.

```
===== SANS schéma (ollama seul) =====
la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin
    3.5 s  REFUSÉ  ```json { "machine": "la presse 3", "symptome": "chauffe, 85 °C, et vibre fort", "urgence": 2, "temperature_c": 85 } ```
Compresseur C2 : bruit métallique au démarrage, rien d'urgent
    3.4 s  REFUSÉ  ```json { "machine": "Compresseur C2", "symptom": "bruit métallique au démarrage", "urgence": 1, "temperature_c": null } ```
fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine
    3.3 s  REFUSÉ  ```json { "machine": "T1", "symptom": "fuite d'huile", "urgency": 2, "temperature_c": null } ```
convoyeur 4 à l'arrêt complet, la ligne est bloquée
    3.3 s  REFUSÉ  ```json { "machine": "Convoyeur 4", "symptom": "Arrêt complet", "urgency": 3, "temperature_c": null } ```
pompe P7 un peu chaude (62 degrés) mais tourne normalement
    3.4 s  REFUSÉ  ```json { "machine": "Pompe P7", "symptom": "chaude", "urgency": 2, "temperature_c": 62 } ```
-> 0/5 réponses valides SANS schéma (ollama seul)

===== AVEC schéma (ollama_incident) =====
la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin
    3.5 s  VALIDE  { "machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85 }
Compresseur C2 : bruit métallique au démarrage, rien d'urgent
    3.2 s  VALIDE  { "machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null }
fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine
    3.2 s  VALIDE  { "machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null }
convoyeur 4 à l'arrêt complet, la ligne est bloquée
    3.3 s  VALIDE  { "machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null }
pompe P7 un peu chaude (62 degrés) mais tourne normalement
    3.3 s  VALIDE  { "machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62 }
-> 5/5 réponses valides AVEC schéma (ollama_incident)

===== extraire_incident (avec schéma et seconde chance) =====
  3.4 s  la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin
         {'machine': 'la presse 3', 'symptome': 'vibration', 'urgence': 3, 'temperature_c': 85.0}
  3.5 s  Compresseur C2 : bruit métallique au démarrage, rien d'urgent
         {'machine': 'Compresseur C2', 'symptome': 'bruit', 'urgence': 1, 'temperature_c': None}
  3.4 s  fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine
         {'machine': 'T1', 'symptome': 'fuite', 'urgence': 2, 'temperature_c': None}
  3.5 s  convoyeur 4 à l'arrêt complet, la ligne est bloquée
         {'machine': 'Convoyeur 4', 'symptome': 'arret', 'urgence': 3, 'temperature_c': None}
  3.7 s  pompe P7 un peu chaude (62 degrés) mais tourne normalement
         {'machine': 'Pompe P7', 'symptome': 'autre', 'urgence': 2, 'temperature_c': 62.0}
```

(captures `02a_sans_schema.png`, `02b_avec_schema.png`, `02c_extraire_incident.png`). Chaque réponse prend entre 3,2 et 3,7 s sur mon portable, avec ou sans schéma : imposer le schéma ne ralentit pas le modèle. Aucune seconde chance n'a été nécessaire avec le schéma.

Sans schéma, les cinq réponses sont refusées pour trois raisons : le JSON est entouré de ```` ```json ```` (ce n'est plus du JSON pur), le modèle invente des noms de champs anglais (`symptom`, `urgency`), et il recopie la phrase au lieu de choisir une valeur de la liste (`"chauffe, 85 °C, et vibre fort"`, `"chaude"`).

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

- Message : « pompe P7 un peu chaude (62 degrés) mais tourne normalement ». Réponse : `{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62}`. Pydantic l'accepte, mais deux champs sont faux : le symptôme est une **surchauffe** légère (pas « autre »), et l'urgence devrait être **1** puisque la pompe « tourne normalement ». C'est une erreur **du modèle** : la valeur juste existait dans la liste.
- Message : « la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin ». Réponse : `symptome: "vibration"`. Ce n'est pas faux, mais c'est incomplet : la presse **chauffe et vibre**, et le formulaire n'accepte qu'un seul symptôme, donc la surchauffe est perdue. Cette erreur vient **du formulaire**, pas du modèle (c'est l'exercice 4 : `symptomes: list[...]`).

Pydantic vérifie la **forme** (un symptôme de la liste, une urgence entre 1 et 3, une température plausible), pas que le contenu correspond au message.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

Meilleur hit@3 : 150 mots, parce qu'un grand morceau contient plus souvent la phrase qui répond. Meilleur hit@1 : 30 mots, parce qu'un petit morceau parle d'une seule chose, donc son vecteur est plus proche de la question et il arrive plus souvent premier.

(Résultat : la première prédiction est à moitié juste, 150 mots est à égalité avec 60 mots pour le hit@3 ; la seconde est fausse, 30 mots a le plus mauvais hit@1 avec 60 mots, et c'est 150 mots qui gagne.)

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement                       # de combien de mots avance chaque morceau
    morceaux = []
    for debut in range(0, len(mots), pas):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):                # le dernier mot est atteint : on s'arrête
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]               # le vecteur de la question, longueur 1
    scores = index.vecteurs @ q                        # un cosinus par morceau, d'un coup
    meilleurs = np.argsort(scores)[::-1][:k]           # du plus grand au plus petit, les k premiers
    return [
        {"source": index.morceaux[i]["source"], "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in meilleurs
    ]
```

`python -m pytest` : `73 passed, 4 warnings in 17.53s` (capture `03_pytest_73_passed.png`).

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos tailles :

```
> python -m maintai.rag.index
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 25 s
> python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
0.672  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.638  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.581  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : La bande transporteuse ne bouge plus, que vérifier en premier ?
  ratée : Il y a une flaque d'huile sous le tour, que faire ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?

> python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 27 s
> python -m maintai.rag.evaluate
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?

> python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 20 s
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```

(captures `04_top3_hit3.png` pour 60 mots, `05a_taille_30.png` et `05b_taille_150.png` ; en refaisant ces captures, les index ont pris 23 s pour 60 mots et 17 s pour 150 mots : la durée varie de quelques secondes d'un essai à l'autre)

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30 mots, 10 | 118 | 27 | 0,53 (8/15) | 0,80 (12/15) |
| 60 mots, 15 (par défaut) | 55 | 25 | 0,53 (8/15) | 0,87 (13/15) |
| 150 mots, 30 | 22 | 20 | **0,67 (10/15)** | **0,87 (13/15)** |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

« Tous les combien faut-il vidanger l'huile de la presse hydraulique ? » (ratée avec 30 et 60 mots). Avec 60 mots, la recherche rend en premier le **début** de `notice_presse_hydraulique.md` (0,572 : « # Notice : presse hydraulique PH-200 (presses 1 à 4) ## Description… »), puis un rapport d'incident de la presse 3 (0,517) et la notice du tour (0,492). La réponse, « Toutes les 4 000 heures : vidange complète de l'huile », est dans le morceau **suivant** de la notice, qui commence par « niveau d'huile au voyant. - Chaque mois… » : en coupant le texte, on a séparé la réponse du titre « presse hydraulique ». Ce morceau parle d'entretien en général, sans dire de quelle machine ; la question, elle, insiste sur « presse hydraulique », donc c'est le morceau du titre qui ressemble le plus à la question. Avec 150 mots, le titre et la liste d'entretien tiennent dans le même morceau, et la question est trouvée. C'est l'idée de l'exercice 5 : remettre le titre au début de chaque morceau.

À l'inverse, 150 mots rate « Où faut-il jeter les chiffons pleins d'huile ? » : la phrase sur le fût rouge est noyée dans un grand morceau du manuel qui parle de plusieurs sujets, et son vecteur, « moyenne » de tout le morceau, s'éloigne de la question.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` : je retiens **150 mots avec un chevauchement de 30**, le meilleur hit@1 (0,67) et le meilleur hit@3 (0,87, à égalité avec 60 mots), au prix d'environ 450 mots à faire lire au LLM en séance 11 (3 morceaux), au lieu de 180 avec 60 mots.

## 5. Questions de compréhension

1. Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?
   Pour pouvoir lui passer n'importe quelle fonction « texte → texte » : le vrai Ollama en service (`ollama_incident`), un faux LLM dans les tests, demain un LLM par API. Les tests peuvent ainsi choisir exactement les réponses (valide, invalide, entourée de ```` ```json ````) et vérifier la seconde chance. Sinon, la fonction appellerait Ollama directement : sur la machine Linux de GitHub, il n'y a ni Ollama ni modèle, donc `ConnectError` et une CI rouge ; et même avec Ollama, les réponses changeraient d'une version du modèle à l'autre, et chaque test prendrait plusieurs secondes.
2. Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?
   Non. Il prouve que **mon code** renvoie la consigne une fois avec l'erreur (« Réponse invalide : … ») et accepte la seconde réponse. C'est le faux LLM qui donne une bonne réponse au second essai, parce que le test l'a programmé ainsi. Le vrai qwen2.5:1.5b peut répéter la même erreur ; seule une mesure avec le vrai modèle (comme `mesure_llm.py` sans schéma) le dirait.
3. Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?
   Parce que chaque modèle range le sens dans son propre espace : les 1 024 nombres de qwen3-embedding n'ont pas la même signification que ceux d'un autre modèle (ni forcément la même longueur). Le cosinus entre un vecteur de question d'un modèle et des vecteurs de morceaux d'un autre ne mesure rien. Si on change de modèle, il faut reconstruire tout l'index.
4. Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?
   Non. Le polycopié donne 0,38 pour une phrase sans rapport, et mes bons résultats sont entre 0,57 et 0,67 (0,672 pour la procédure de vibration). 0,40 est donc à peine au-dessus du bruit : le morceau n'a sans doute rien à voir. Le cosinus n'a de sens que comparé aux autres scores du même modèle : il faudrait un seuil (par exemple 0,5) sous lequel on répond « je n'ai pas trouvé ».

## 6. Le rendu Git

- Branche `tp8` ; commits : starter (`63a1d2f`), sprint 1 (`Incident`, `extraire_incident`, `mesure_llm.py`), sprint 2 (`2910327`, `decouper` et `chercher`), capture rangée (`4a89bc6`), puis compte rendu et ADR 007.
- Pull request : #14, https://github.com/Sabrineloksairi/app-intelligente/pull/14
- CI : verte (73 passed sur la machine Linux de GitHub, sans Ollama, grâce au faux LLM et au faux modèle d'embedding).
- `git status` avant chaque commit : ni `.venv`, ni `index/`, ni `.env`, ni `data/*.csv`.
- Tag `tp8` : créé sur `main` juste après la fusion de la pull request.

## 7. Ce qui reste flou

Je ne sais pas comment vérifier automatiquement qu'un incident est **juste** et pas seulement valide : Pydantic accepte « autre, urgence 2 » pour la pompe P7 alors que c'est faux, et je ne vois pas de règle simple pour l'attraper sans relire chaque message. Je ne sais pas non plus comment choisir la taille des morceaux avec seulement 15 questions : une question de plus ou de moins change le hit@1 de 0,07, donc la différence entre 0,53 et 0,67 n'est peut-être pas solide. Enfin, je me demande comment le LLM de la séance 11 se comportera avec des morceaux de 150 mots qui mélangent plusieurs sujets, et s'il citera la bonne phrase.
