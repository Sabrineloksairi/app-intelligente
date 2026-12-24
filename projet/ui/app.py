"""Interface du planificateur. Lancement : python -m streamlit run ui/app.py"""
import os
from datetime import datetime

import httpx
import pandas as pd
import streamlit as st

from livrai.client import APIError, LivraiClient, lire_commandes

PAR_PAGE = 15
DELAIS = {"Standard Class": 4, "Second Class": 2, "First Class": 1, "Same Day": 0}

st.set_page_config(page_title="LivrAI", page_icon="📦", layout="wide")
st.title("LivrAI · commandes à risque de retard")

with st.sidebar:
    url = st.text_input("URL de l'API", os.getenv("LIVRAI_API_URL", "http://localhost:8000"))
    cle = st.text_input("Clé API", type="password")
    st.caption("LivrAI recommande, le planificateur décide.")

api = LivraiClient(url, cle)


def appeler(f, *args, **kwargs):
    """Appelle l'API ; en cas d'échec, affiche l'erreur et rend None."""
    try:
        return f(*args, **kwargs)
    except APIError as e:
        if e.status_code == 422 and isinstance(e.detail, list):
            d = e.detail[0]
            st.error(f"Donnée refusée ({' > '.join(map(str, d['loc'][1:]))}) : {d['msg']}")
        else:
            st.error(f"Erreur {e.status_code} : {e.detail}")
    except httpx.HTTPError:
        st.error("API injoignable : est-elle lancée, et l'URL est-elle la bonne ?")
    return None


def raisons(p: dict) -> str:
    return ", ".join(f"{f['variable']} ({f['effet'] * 100:+.0f} pts)" for f in p["facteurs"])


def decider(p: dict, decision: str) -> None:
    corps = {"id_commande": p["id_commande"], "action_proposee": p["action"],
             "probabilite": p["probabilite"], "decision": decision}
    if appeler(api.decision, **corps):
        st.session_state.decisions[p["id_commande"]] = decision


onglet_jour, onglet_une, onglet_aide = st.tabs(["Commandes du jour", "Commande isolée", "Procédures"])

with onglet_jour:
    fichier = st.file_uploader("Fichier CSV des commandes du jour", type="csv")
    if fichier and st.button("Analyser", type="primary"):
        try:
            commandes = lire_commandes(fichier)
        except (ValueError, pd.errors.ParserError) as e:
            st.error(f"Fichier illisible. {e}")
        else:
            predictions = appeler(api.predict_batch, commandes)
            if predictions is not None:
                st.session_state.predictions = [c | p for c, p in zip(commandes, predictions, strict=True)]
                st.session_state.decisions = {}

    if "predictions" in st.session_state:
        toutes = st.session_state.predictions
        risque = sorted((p for p in toutes if p["alerte"]), key=lambda p: -p["probabilite"])
        c1, c2, c3 = st.columns(3)
        c1.metric("Commandes", len(toutes))
        c2.metric("À risque", len(risque))
        c3.metric("Décisions prises", len(st.session_state.decisions))

        pages = max(1, -(-len(risque) // PAR_PAGE))
        page = st.number_input(f"Page (sur {pages})", 1, pages, 1) if pages > 1 else 1
        largeurs = [1, 2, 1, 2, 5, 3]
        for col, titre in zip(st.columns(largeurs),
                              ["N°", "Envoi", "Risque", "Action proposée", "Pourquoi", "Décision"],
                              strict=True):
            col.markdown(f"**{titre}**")
        for i, p in enumerate(risque[(page - 1) * PAR_PAGE:page * PAR_PAGE], (page - 1) * PAR_PAGE):
            a, b, c, d, e, f = st.columns(largeurs)
            a.write(p["id_commande"])
            b.write(f"{p['mode_envoi']}, {p['pays']}")
            c.write(f"{p['probabilite']:.0%}")
            d.write(p["action"])
            e.caption(raisons(p))
            prise = st.session_state.decisions.get(p["id_commande"])
            if prise:
                f.write(prise)
            else:
                oui, non = f.columns(2)
                oui.button("Accepter", key=f"oui-{i}", on_click=decider, args=(p, "acceptée"))
                non.button("Refuser", key=f"non-{i}", on_click=decider, args=(p, "refusée"))

with onglet_une, st.form("commande"):
    g, m, d = st.columns(3)
    corps = {
        "mode_envoi": g.selectbox("Mode d'envoi", list(DELAIS)),
        "marche": g.selectbox("Marché", ["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"]),
        "region": g.text_input("Région", "Western Europe"),
        "pays": g.text_input("Pays (nom utilisé dans les données)", "Francia"),
        "categorie": m.text_input("Catégorie", "Cleats"),
        "departement": m.text_input("Rayon", "Apparel"),
        "prix_produit": m.number_input("Prix du produit", 0.0, 100_000.0, 59.99),
        "quantite": m.number_input("Quantité", 1, 1000, 1),
        "taux_remise": d.slider("Remise", 0.0, 1.0, 0.0),
        "segment_client": d.selectbox("Segment", ["Consumer", "Corporate", "Home Office"]),
        "paiement": d.selectbox("Paiement", ["DEBIT", "TRANSFER", "PAYMENT", "CASH"]),
    }
    jour, heure = d.date_input("Date de commande"), d.time_input("Heure de commande")
    if st.form_submit_button("Estimer le risque", type="primary"):
        corps |= {"delai_promis_jours": DELAIS[corps["mode_envoi"]],
                  "date_commande": datetime.combine(jour, heure).isoformat()}
        p = appeler(api.predict, corps)
        if p:
            st.metric("Risque de retard", f"{p['probabilite']:.0%}")
            (st.warning if p["alerte"] else st.success)(f"Action proposée : {p['action']}")
            st.caption("Pourquoi : " + raisons(p))

with onglet_aide:
    with st.form("question"):
        texte = st.text_input("Votre question sur une procédure logistique", max_chars=500)
        poser = st.form_submit_button("Demander", type="primary")
    if poser and len(texte.strip()) < 3:
        st.warning("Écrivez d'abord une question.")
    elif poser:
        with st.spinner("Recherche dans les procédures..."):
            rep = appeler(api.question, texte)
        if rep:
            st.info(rep["reponse"])
            if rep["extrait"]:
                st.markdown("> " + rep["extrait"].replace("\n", " "))
            st.caption("Sources : " + (", ".join(rep["sources"]) or "aucune"))
            if rep["sources"]:
                st.caption("L'assistant peut se tromper : vérifiez dans le document cité.")
