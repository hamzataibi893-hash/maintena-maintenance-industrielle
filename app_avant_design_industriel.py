import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
import metier as m

st.set_page_config(page_title='Maintena | Maintenance industrielle',page_icon='⚙',layout='wide')
st.markdown('''<style>
.stApp{background:#f2f5f9;color:#23354b}.block-container{max-width:1450px;padding-top:2rem}
h1,h2,h3{color:#172f4e;letter-spacing:-.035em}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid #dce4ee}
[data-testid="stMetric"]{background:#fff;border:1px solid #e0e7ef;border-top:3px solid #2563eb;padding:22px;border-radius:14px}
[data-testid="stForm"]{background:#fff;padding:23px;border:1px solid #dfe7f1;border-radius:14px}
.hero{background:linear-gradient(115deg,#12345c,#2563a8);border-radius:20px;padding:32px 36px;margin-bottom:28px;color:white}
.hero h1{color:white;font-size:2.6rem;margin:8px 0}.hero p{color:#cfe2f5;font-size:17px;margin:0;line-height:1.6}
.hero span{font-size:14px;letter-spacing:.13em;color:#9ecbff}
button[kind="primary"],button[kind="primaryFormSubmit"]{background:#2563eb;border:0;border-radius:8px}
</style>''',unsafe_allow_html=True)
m.initialiser()
with st.sidebar:
    st.title('Maintena')
    st.caption('MAINTENANCE INDUSTRIELLE')
    page=st.radio('Espace de travail',['Tableau de bord','Parc machines','Déclarer une panne','Interventions','Historique'])
    st.divider()
    st.caption('Application locale · SQLite')
    st.caption('Les noms saisis identifient les acteurs ; ils ne constituent pas une authentification.')

st.markdown('<div class="hero"><span>MAINTENANCE • QUALITÉ • TRAÇABILITÉ</span><h1>Chaque intervention compte.</h1><p>Déclarez les incidents, coordonnez les actions et conservez la mémoire de vos équipements.</p></div>',unsafe_allow_html=True)
if st.session_state.get('confirmation'):
    st.success(st.session_state.pop('confirmation'))
machines,interventions=m.donnees()
df=pd.DataFrame(interventions)


def terminer(message):
    st.session_state['confirmation']=message
    st.rerun()


def tableau(lignes):
    if not lignes:
        st.info('Aucun enregistrement pour le moment.')
    else:
        st.dataframe(pd.DataFrame(lignes),hide_index=True,width='stretch')


if page=='Tableau de bord':
    st.header('Vue d’ensemble')
    colonnes=st.columns(4)
    ouvertes=[i for i in interventions if i['statut']!='Clôturée']
    for col,nom,valeur in zip(colonnes,['Machines référencées','Interventions ouvertes','En attente de validation','Interventions clôturées'],[len(machines),len(ouvertes),sum(i['statut']=='À valider' for i in interventions),sum(i['statut']=='Clôturée' for i in interventions)]):
        col.metric(nom,valeur)
    st.subheader('Activité de maintenance')
    if df.empty:
        st.info('Ajoute une machine, puis déclare une première panne pour démarrer.')
    else:
        a,b=st.columns(2)
        for col,champ,titre in [(a,'statut','Répartition des statuts'),(b,'priorite','Priorités des demandes')]:
            comptes=df[champ].value_counts().rename_axis(champ).reset_index(name='Nombre')
            fig=px.bar(comptes,x=champ,y='Nombre',title=titre,color_discrete_sequence=['#2563eb'])
            fig.update_layout(template='plotly_white',height=310)
            col.plotly_chart(fig,width='stretch')
        st.subheader('Dernières demandes')
        st.dataframe(df[['id','code','titre','priorite','statut','technicien','cree_le']].head(10),hide_index=True,width='stretch')
    st.caption('Une demande ouverte ne signifie pas automatiquement que la machine est arrêtée. La disponibilité et le temps d’arrêt ne sont pas encore mesurés.')

elif page=='Parc machines':
    st.header('Parc machines')
    with st.expander('Ajouter un équipement',expanded=not machines):
        with st.form('machine'):
            a,b=st.columns(2)
            code=a.text_input('Code machine',placeholder='PRESSE-001')
            nom=b.text_input('Désignation',placeholder='Presse hydraulique')
            zone=a.text_input('Zone / atelier')
            criticite=b.selectbox('Criticité',['Faible','Moyenne','Élevée'])
            description=st.text_area('Description technique')
            ajouter=st.form_submit_button('Enregistrer la machine',type='primary')
        if ajouter:
            try:
                m.ajouter_machine(code,nom,zone,criticite,description)
                terminer('Machine enregistrée.')
            except sqlite3.IntegrityError:
                st.error('Ce code machine existe déjà.')
            except ValueError as e:st.error(str(e))
    tableau(machines)
    if machines:
        st.download_button('Exporter le parc CSV',pd.DataFrame(machines).to_csv(index=False).encode('utf-8-sig'),'machines.csv','text/csv')

elif page=='Déclarer une panne':
    st.header('Nouvelle demande d’intervention')
    if not machines:st.info('Ajoute d’abord une machine dans le parc.')
    else:
        choix={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
        with st.form('declaration'):
            machine=st.selectbox('Équipement concerné',list(choix),format_func=choix.get)
            titre=st.text_input('Titre du problème')
            description=st.text_area('Symptômes observés et contexte')
            a,b=st.columns(2)
            priorite=a.selectbox('Priorité',['Basse','Normale','Haute','Urgente'],index=1)
            auteur=b.text_input('Déclarant')
            declarer=st.form_submit_button('Créer la demande',type='primary')
        if declarer:
            try:
                identifiant=m.declarer(machine,titre,description,priorite,auteur)
                terminer(f'Demande n° {identifiant} enregistrée.')
            except ValueError as e:st.error(str(e))

elif page=='Interventions':
    st.header('Suivi des interventions')
    st.caption('Signalée → Affectée → En cours → À valider → Clôturée. Une validation refusée renvoie l’intervention en cours.')
    filtre=st.multiselect('Statuts affichés',m.ETATS,default=m.ETATS[:-1])
    visibles=[i for i in interventions if i['statut'] in filtre]
    if not visibles:st.info('Aucune intervention correspondant au filtre.')
    else:
        choix={i['id']:f"#{i['id']} · {i['code']} · {i['titre']} · {i['statut']}" for i in visibles}
        identifiant=st.selectbox('Intervention',list(choix),format_func=choix.get)
        intervention=next(i for i in visibles if i['id']==identifiant)
        st.subheader(intervention['titre'])
        st.write(intervention['description'])
        st.write(f"**Machine :** {intervention['code']} · **Priorité :** {intervention['priorite']} · **Technicien :** {intervention['technicien'] or 'Non affecté'}")
        statut=intervention['statut']
        if statut=='Clôturée':st.success('Intervention clôturée. Son historique reste consultable.')
        else:
            with st.form(f'action_{identifiant}_{statut}'):
                auteur=st.text_input('Votre nom')
                technicien=diagnostic=actions=''
                duree=0
                if statut=='Signalée':
                    technicien=st.text_input('Technicien à affecter')
                    cible='Affectée'
                elif statut=='Affectée':cible='En cours'
                elif statut=='En cours':
                    diagnostic=st.text_area('Diagnostic',value=intervention['diagnostic'])
                    actions=st.text_area('Actions réalisées',value=intervention['actions'])
                    duree=st.number_input('Durée cumulée de travail (minutes)',min_value=1,value=max(1,intervention['duree_minutes']))
                    cible='À valider'
                else:
                    decision=st.radio('Décision',['Valider la remise en service','Demander une reprise'])
                    cible='Clôturée' if decision=='Valider la remise en service' else 'En cours'
                    st.write('**Diagnostic :**',intervention['diagnostic'])
                    st.write('**Actions :**',intervention['actions'])
                commentaire=st.text_area('Commentaire de suivi / validation')
                soumettre=st.form_submit_button(f'Passer au statut : {cible}',type='primary')
            if soumettre:
                try:
                    m.transition(identifiant,statut,cible,auteur,commentaire,technicien,diagnostic,actions,duree)
                    terminer(f'Intervention n° {identifiant} mise à jour.')
                except ValueError as e:st.error(str(e))
        st.subheader('Journal de l’intervention')
        tableau(m.journal(identifiant))

else:
    st.header('Historique par équipement')
    if not machines:st.info('Le parc est vide.')
    else:
        choix={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
        machine=st.selectbox('Machine',list(choix),format_func=choix.get)
        lignes=[i for i in interventions if i['machine_id']==machine]
        tableau(lignes)
        if lignes:
            st.download_button('Exporter les interventions CSV',pd.DataFrame(lignes).to_csv(index=False).encode('utf-8-sig'),'historique_maintenance.csv','text/csv')
            identifiant=st.selectbox('Consulter le journal', [i['id'] for i in lignes])
            tableau(m.journal(identifiant))

st.divider()
st.caption('Maintena · Maintenance industrielle · Horodatages UTC · Sauvegarder maintenance.db pour conserver les données.')
