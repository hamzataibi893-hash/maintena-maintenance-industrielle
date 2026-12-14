"""Plans périodiques et historique de maintenance préventive."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import metier as m
import photos


def aujourd_hui():
    return datetime.now(ZoneInfo('Africa/Casablanca')).date()


def initialiser():
    with m.connecter() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS plans_preventifs (
            id INTEGER PRIMARY KEY,
            machine_id INTEGER NOT NULL REFERENCES machines(id),
            operation TEXT NOT NULL, consignes TEXT NOT NULL,
            responsable TEXT NOT NULL, periodicite_jours INTEGER NOT NULL CHECK(periodicite_jours>0),
            prochaine_date TEXT NOT NULL, cree_le TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS realisations_preventives (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES plans_preventifs(id),
            echeance_prevue TEXT NOT NULL, date_realisation TEXT NOT NULL,
            technicien TEXT NOT NULL, actions TEXT NOT NULL,
            duree_minutes INTEGER NOT NULL CHECK(duree_minutes>0),
            resultat TEXT NOT NULL, enregistre_le TEXT NOT NULL,
            UNIQUE(plan_id,echeance_prevue)
        );
        ''')


def creer(machine_id, operation, consignes, responsable, periodicite, premiere_date):
    import comptes
    comptes.exiger("Responsable")
    if not all(x.strip() for x in [operation,consignes,responsable]):
        raise ValueError('Renseigne l’opération, les consignes et le responsable.')
    if not isinstance(periodicite,int) or periodicite<=0:
        raise ValueError('La périodicité doit être un nombre entier de jours positif.')
    premiere_date=date.fromisoformat(str(premiere_date))
    with m.connecter() as con:
        return con.execute('''INSERT INTO plans_preventifs
            (machine_id,operation,consignes,responsable,periodicite_jours,prochaine_date,cree_le)
            VALUES (?,?,?,?,?,?,?)''',(machine_id,operation.strip(),consignes.strip(),responsable.strip(),periodicite,premiere_date.isoformat(),m.maintenant())).lastrowid


def plans():
    with m.connecter() as con:
        lignes=[dict(r) for r in con.execute('''SELECT p.*,m.code,m.nom,m.zone FROM plans_preventifs p
            JOIN machines m ON m.id=p.machine_id ORDER BY p.prochaine_date,p.id''')]
    for r in lignes:
        delta=(date.fromisoformat(r['prochaine_date'])-aujourd_hui()).days
        r['jours_avant_echeance']=delta
        r['etat']='En retard' if delta<0 else ('À faire aujourd’hui' if delta==0 else ('À venir sous 7 jours' if delta<=7 else 'Planifiée'))
    return lignes


def realiser(plan_id, echeance_attendue, jour, technicien, actions, duree, resultat, images=None):
    import comptes
    comptes.exiger("Technicien","Responsable")
    technicien=comptes.acteur()
    jour=date.fromisoformat(str(jour))
    if jour>aujourd_hui():
        raise ValueError('Une opération réalisée ne peut pas être datée dans le futur.')
    if not technicien.strip() or not actions.strip() or duree<=0:
        raise ValueError('Technicien, actions réalisées et durée positive sont obligatoires.')
    if resultat not in ['Conforme','Anomalie constatée']:
        raise ValueError('Résultat non reconnu.')
    with m.connecter() as con:
        con.execute('BEGIN IMMEDIATE')
        plan=con.execute('SELECT * FROM plans_preventifs WHERE id=?',(plan_id,)).fetchone()
        if plan is None or plan['prochaine_date']!=echeance_attendue:
            raise ValueError('Cette échéance a déjà été traitée. Actualise le planning.')
        derniere=con.execute('SELECT MAX(date_realisation) FROM realisations_preventives WHERE plan_id=?',(plan_id,)).fetchone()[0]
        if derniere and jour<=date.fromisoformat(derniere):
            raise ValueError('Ce plan a déjà une réalisation à cette date ou après. Choisis une date ultérieure.')
        identifiant=con.execute('''INSERT INTO realisations_preventives
            (plan_id,echeance_prevue,date_realisation,technicien,actions,duree_minutes,resultat,enregistre_le)
            VALUES (?,?,?,?,?,?,?,?)''',(plan_id,echeance_attendue,jour.isoformat(),technicien.strip(),actions.strip(),int(duree),resultat,m.maintenant())).lastrowid
        if images:
            photos.enregistrer(con,images,realisation_id=identifiant)
        # Une nouvelle échéance est calculée après la réalisation réelle.
        prochaine=jour+timedelta(days=plan['periodicite_jours'])
        con.execute('UPDATE plans_preventifs SET prochaine_date=? WHERE id=?',(prochaine.isoformat(),plan_id))
    return identifiant,prochaine


def historique():
    with m.connecter() as con:
        return [dict(r) for r in con.execute('''SELECT r.*,p.operation,m.code FROM realisations_preventives r
            JOIN plans_preventifs p ON p.id=r.plan_id JOIN machines m ON m.id=p.machine_id
            ORDER BY r.date_realisation DESC,r.id DESC''')]


def afficher(machines):
    import pandas as pd
    import streamlit as st
    import comptes
    u=comptes.exiger()
    st.header('Maintenance préventive')
    st.caption('Planification calendaire par machine. Dates affichées selon Africa/Casablanca.')
    liste=plans()
    a,b,c=st.columns(3)
    a.metric('Plans périodiques',len(liste))
    b.metric('Échéances en retard',sum(p['jours_avant_echeance']<0 for p in liste))
    c.metric('À faire sous 7 jours',sum(0<=p['jours_avant_echeance']<=7 for p in liste))
    planning,nouveau,execution,archive=st.tabs(['Planning','Créer un plan','Enregistrer une réalisation','Historique préventif'])
    with planning:
        etats=st.multiselect('État des échéances',['En retard','À faire aujourd’hui','À venir sous 7 jours','Planifiée'],default=['En retard','À faire aujourd’hui','À venir sous 7 jours','Planifiée'])
        visibles=[p for p in liste if p['etat'] in etats]
        if visibles:
            tableau=pd.DataFrame(visibles)[['id','code','operation','responsable','periodicite_jours','prochaine_date','etat']]
            st.dataframe(tableau,hide_index=True,width='stretch')
            st.download_button('Exporter le planning CSV',tableau.to_csv(index=False).encode('utf-8-sig'),'planning_preventif.csv','text/csv')
        else:st.info('Aucune échéance correspondant au filtre.')
        st.caption('Les retards sont calculés à l’ouverture de l’application ; aucune notification externe n’est envoyée.')
    with nouveau:
        if u["role"]!="Responsable":
            st.info("La création des plans est réservée au responsable.")
        if not machines:st.info('Ajoute d’abord une machine dans le parc.')
        else:
            choix={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
            with st.form('nouveau_plan'):
                machine=st.selectbox('Machine concernée',list(choix),format_func=choix.get)
                operation=st.text_input('Opération',placeholder='Contrôle et lubrification')
                consignes=st.text_area('Consignes / points à vérifier')
                responsable=st.text_input('Responsable du plan')
                a,b=st.columns(2)
                periode=a.number_input('Périodicité (jours)',min_value=1,max_value=3650,value=30)
                premiere=b.date_input('Première échéance',value=aujourd_hui())
                envoyer=st.form_submit_button('Créer le plan préventif',type='primary',disabled=u['role']!='Responsable')
            if envoyer:
                try:
                    creer(machine,operation,consignes,responsable,int(periode),premiere)
                    st.session_state['confirmation']='Plan préventif créé.';st.rerun()
                except ValueError as e:st.error(str(e))
    with execution:
        if not liste:st.info('Crée un plan pour enregistrer une opération préventive.')
        else:
            choix={p['id']:f"{p['code']} · {p['operation']} · {p['prochaine_date']}" for p in liste}
            identifiant=st.selectbox('Opération à réaliser',list(choix),format_func=choix.get)
            plan=next(p for p in liste if p['id']==identifiant)
            st.write('**Consignes :**',plan['consignes'])
            fichiers_photos=photos.saisie(f'preventif_{identifiant}')
            with st.form(f'realiser_preventif_{identifiant}'):
                jour=st.date_input('Date réelle de réalisation',value=aujourd_hui(),max_value=aujourd_hui())
                technicien=st.text_input('Technicien ayant réalisé l’opération',value=comptes.acteur(),disabled=True)
                actions=st.text_area('Actions et observations')
                duree=st.number_input('Durée réelle (minutes)',min_value=1,value=30)
                resultat=st.selectbox('Résultat',['Conforme','Anomalie constatée'])
                confirmer=st.form_submit_button('Enregistrer la réalisation',type='primary',disabled=u['role']=='Opérateur')
            st.caption('Prochaine échéance = date réelle de réalisation + périodicité. Les échéances manquées ne sont pas comptées comme réalisées.')
            if confirmer:
                try:
                    images=photos.preparer(fichiers_photos)
                    _,prochaine=realiser(identifiant,plan['prochaine_date'],jour,technicien,actions,int(duree),resultat,images=images)
                    st.session_state['confirmation']=f'Opération enregistrée. Prochaine échéance : {prochaine}.'
                    if resultat=='Anomalie constatée':st.session_state['confirmation']+=' Crée une demande corrective dans « Déclarer une panne ».'
                    st.rerun()
                except ValueError as e:st.error(str(e))
    with archive:
        lignes=historique()
        if lignes:
            tableau=pd.DataFrame(lignes)
            st.dataframe(tableau,hide_index=True,width='stretch')
            selection=st.selectbox('Photos d’une réalisation', [r['id'] for r in lignes])
            photos.galerie(realisation_id=selection,cle='photos_preventif')
            st.download_button('Exporter les réalisations CSV',tableau.to_csv(index=False).encode('utf-8-sig'),'historique_preventif.csv','text/csv')
        else:st.info('Aucune réalisation préventive enregistrée.')
