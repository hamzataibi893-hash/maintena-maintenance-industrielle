"""Signalement explicite des données fictives, sans modifier les données."""
import metier as m


def present():
    with m.connecter() as con:
        table=con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lots_demo'").fetchone()
        return bool(table and con.execute('SELECT 1 FROM lots_demo LIMIT 1').fetchone())


def afficher():
    import streamlit as st
    if present():
        st.info('DÉMONSTRATION — Les équipements DEMO et les demandes [DÉMO] sont fictifs. Ils illustrent les fonctionnalités ; leurs indicateurs ne représentent pas des résultats d’une usine cliente.')
