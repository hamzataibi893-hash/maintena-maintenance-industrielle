"""Écrans complémentaires : pièces de rechange et sauvegardes."""
import sqlite3
import hashlib
import pandas as pd
import streamlit as st
import comptes
import extensions as x
import metier as m


def stock(interventions):
    u=comptes.exiger();st.header('Pièces de rechange')
    lignes=x.stock()
    alertes=[p for p in lignes if p['stock']<=p['seuil']]
    if alertes:st.warning(f'{len(alertes)} référence(s) au seuil de réapprovisionnement ou en dessous.')
    if lignes:st.dataframe(pd.DataFrame(lignes),hide_index=True,width='stretch')
    else:st.info('Le catalogue est vide.')
    if u['role']=='Responsable':
        with st.expander('Créer une référence'):
            with st.form('creer_piece'):
                reference=st.text_input('Référence')
                designation=st.text_input('Désignation')
                unite=st.text_input('Unité',value='pièce')
                seuil=st.number_input('Seuil de réapprovisionnement',min_value=0,value=2)
                envoyer=st.form_submit_button('Créer la référence')
            if envoyer:
                try:x.creer_piece(reference,designation,unite,int(seuil));st.rerun()
                except ValueError as e:st.error(str(e))
                except sqlite3.IntegrityError:st.error('Cette référence existe déjà.')
    if lignes and u['role'] in ['Technicien','Responsable']:
        choix={p['id']:f"{p['reference']} · {p['designation']} · stock {p['stock']}" for p in lignes}
        mode=st.radio('Mouvement',['Consommation sur intervention']+(['Réapprovisionnement'] if u['role']=='Responsable' else []))
        candidats=[i for i in interventions if i['statut']=='En cours' and (u['role']=='Responsable' or i['technicien']==u['login'])]
        if mode=='Consommation sur intervention' and not candidats:st.info('Aucune intervention en cours accessible pour consommer des pièces.')
        else:
            with st.form('mouvement_stock'):
                piece=st.selectbox('Pièce',list(choix),format_func=choix.get)
                quantite=st.number_input('Quantité',min_value=1,value=1)
                identifiant=None
                if mode=='Consommation sur intervention':
                    noms={i['id']:f"#{i['id']} · {i['code']} · {i['titre']}" for i in candidats}
                    identifiant=st.selectbox('Intervention',list(noms),format_func=noms.get)
                motif=st.text_input('Motif / référence de livraison')
                envoyer=st.form_submit_button('Enregistrer le mouvement',type='primary')
            if envoyer:
                try:
                    x.mouvement(piece,int(quantite)*(1 if mode=='Réapprovisionnement' else -1),motif,identifiant)
                    st.session_state['confirmation']='Mouvement enregistré.';st.rerun()
                except ValueError as e:st.error(str(e))
    st.subheader('Historique des mouvements')
    mouvements=x.mouvements()
    if mouvements:
        df=pd.DataFrame(mouvements);st.dataframe(df,hide_index=True,width='stretch')
        st.download_button('Exporter les mouvements CSV',df.to_csv(index=False).encode('utf-8-sig'),'mouvements_stock.csv','text/csv')


def sauvegardes():
    comptes.exiger('Responsable')
    st.header('Sauvegarde et restauration')
    st.write('La base SQLite contient les machines, interventions, comptes, photos, plans préventifs et mouvements de stock. Les sessions de connexion sont exclues des sauvegardes téléchargées.')
    st.caption('Conserve les sauvegardes dans un emplacement protégé : elles contiennent les photos et les données des collaborateurs. Le code et l’image d’arrière-plan restent dans le dossier du projet.')
    if st.button('Préparer une sauvegarde complète',type='primary'):
        st.session_state['sauvegarde_preparee']=x.sauvegarder()
    if 'sauvegarde_preparee' in st.session_state:
        st.download_button('Télécharger la sauvegarde SQLite',st.session_state['sauvegarde_preparee'],'maintena_sauvegarde.db','application/octet-stream')
        st.caption('Instantané figé au clic sur « Préparer ». Prépare une nouvelle sauvegarde après de nouvelles saisies.')
    st.divider();st.subheader('Restaurer une sauvegarde')
    fichier=st.file_uploader('Sauvegarde SQLite de cette version',type=['db'])
    if not fichier:return
    contenu=fichier.getvalue()
    try:resume=x.verifier_sauvegarde(contenu)
    except ValueError as e:st.error(str(e));return
    st.write('**Contenu vérifié :**',resume)
    st.warning('La restauration remplace les données et les comptes actuels par ceux de la sauvegarde et déconnecte tous les utilisateurs. Une copie de sécurité de la base actuelle sera créée avant le remplacement.')
    with st.form('restaurer_base'):
        confirmation=st.text_input('Pour confirmer, saisis RESTAURER')
        mdp=st.text_input('Ton mot de passe actuel',type='password')
        accord=st.checkbox('Je connais les identifiants d’un responsable présent dans la sauvegarde.')
        envoyer=st.form_submit_button('Restaurer cette sauvegarde')
    if envoyer:
        if confirmation!='RESTAURER' or not accord:st.error('Confirme explicitement le remplacement et l’accès au compte sauvegardé.')
        else:
            try:
                x.restaurer(contenu,mdp)
                st.session_state.clear();st.rerun()
            except ValueError as e:st.error(str(e))
