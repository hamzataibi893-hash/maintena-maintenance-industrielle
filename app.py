import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
import metier as m
import preventif
import photos
import comptes
import rfid
import demonstration
import extensions
import espaces
import documents_maintenance as documents

st.set_page_config(page_title='Maintena | Maintenance industrielle',page_icon='⚙',layout='wide')
from pathlib import Path
import base64

@st.cache_data
def charger_image_fond(chemin, modification):
    return base64.b64encode(Path(chemin).read_bytes()).decode("ascii")

racine = Path(__file__).parent
css = (racine / "interface.css").read_text(encoding="utf-8")
image_fond = racine / "assets" / "atelier_maintenance.png"
if image_fond.exists():
    image_encodee = charger_image_fond(str(image_fond), image_fond.stat().st_mtime_ns)
    css = css.replace("__INDUSTRIAL_BG__", "data:image/png;base64," + image_encodee)
else:
    css = css.replace("__INDUSTRIAL_BG__", "")
st.markdown("<style>" + css + "</style>",unsafe_allow_html=True)
m.initialiser()
preventif.initialiser()
photos.initialiser()
comptes.initialiser()
extensions.initialiser()
rfid.initialiser()
utilisateur=comptes.portail()
with st.sidebar:
    st.title('Maintena')
    st.caption('MAINTENANCE INDUSTRIELLE')
    menus=['Tableau de bord','Parc machines','Déclarer une panne','Interventions','Maintenance préventive','Pièces de rechange','Historique','Mon compte']
    if utilisateur['role']=='Responsable':menus+=['Comptes et rôles','Badges RFID','Sauvegardes']
    qr_machine=st.query_params.get('machine')
    if qr_machine and st.session_state.get('qr_ouvert')!=qr_machine:
        st.session_state['navigation']='Historique'
        st.session_state['qr_ouvert']=qr_machine
    page=st.radio('Espace de travail',menus,key='navigation')
    st.write(f"**{utilisateur['nom']}** · {utilisateur['role']}")
    if st.button('Se déconnecter'):
        comptes.deconnexion(st.session_state['jeton'])
        st.session_state.clear();st.rerun()
    st.divider()
    st.caption('Application locale · SQLite')
    st.caption('Actions identifiées par compte · Sessions de 8 heures.')

st.markdown('<div class="masthead"><strong>MAINTENA / OPÉRATIONS INDUSTRIELLES</strong><span>Gestion des équipements et des interventions</span></div><div class="hero"><div><div class="eyebrow">CENTRE DE MAINTENANCE</div><h1>Maîtrisez vos interventions.<br>Préservez votre savoir-faire.</h1><p>Une vue structurée de votre parc, des demandes de maintenance et des actions réalisées. Chaque passage reste documenté, de la déclaration à la validation.</p><div class="tags"><span>Parc machines</span><span>Maintenance corrective</span><span>Traçabilité</span></div></div><div class="equipment"><svg viewBox="0 0 460 180" role="img" aria-label="Illustration technique d’une installation industrielle"><defs><pattern id="grille" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" fill="none" stroke="#dce5ed" stroke-width=".7"/></pattern></defs><rect width="460" height="180" fill="url(#grille)"/><g stroke="#6f889e" stroke-width="2" fill="#e4ebf2"><path d="M25 145V65H110V145M38 65V40H95V65"/><rect x="45" y="83" width="44" height="32" rx="2"/><rect x="157" y="56" width="118" height="89" rx="3"/><rect x="174" y="74" width="49" height="43" fill="#d8eafb"/><path d="M171 145V156H262V145M185 56V35H246V56"/><rect x="326" y="75" width="100" height="70" rx="3"/><path d="M110 117H157M275 117H326M15 156H440"/></g><g fill="#297abe"><rect x="180" y="81" width="37" height="4"/><rect x="180" y="91" width="26" height="4"/><rect x="180" y="101" width="32" height="4"/><rect x="341" y="89" width="69" height="5"/></g><g fill="#6e879d" font-family="monospace" font-size="11"><text x="32" y="174">ÉQUIPEMENT</text><text x="171" y="174">INTERVENTION</text><text x="334" y="174">CONTRÔLE</text></g></svg><div class="equipment-caption"><span>PARC / ACTIONS / HISTORIQUE</span><span>SCHÉMA ILLUSTRATIF</span></div></div></div>',unsafe_allow_html=True)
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
    st.header('Supervision de la maintenance')
    st.caption('Indicateurs issus des enregistrements de votre atelier.')
    if demonstration.present():
        with st.expander('Parcours de présentation client'):
            st.markdown('1. Montrer le parc et les retards.\n2. Choisir **Fuite d’huile au raccord du vérin**.\n3. Affecter, démarrer et consommer une pièce de joint.\n4. Soumettre, valider et générer le rapport PDF.\n5. Montrer le préventif et la traçabilité.')
            st.caption('Jeu de données exemple. Le guide complet se trouve dans GUIDE_PRESENTATION.md.')
    colonnes=st.columns(4)
    ouvertes=[i for i in interventions if i['statut']!='Clôturée']
    for col,nom,valeur in zip(colonnes,['Machines référencées','Interventions ouvertes','En attente de validation','Interventions clôturées'],[len(machines),len(ouvertes),sum(i['statut']=='À valider' for i in interventions),sum(i['statut']=='Clôturée' for i in interventions)]):
        col.metric(nom,valeur)
    st.markdown('<div class="workflow"><span><b>Déclarer</b> un incident</span><span><b>Affecter</b> une intervention</span><span><b>Réaliser</b> les actions</span><span><b>Valider</b> la remise en service</span></div>',unsafe_allow_html=True)
    plans_preventifs=preventif.plans()
    retards=sum(p['jours_avant_echeance']<0 for p in plans_preventifs)
    if retards:
        st.warning(f'{retards} échéance(s) de maintenance préventive en retard. Consulte le planning préventif.')
    retards_correctifs=[i for i in interventions if i['statut']!='Clôturée' and i.get('echeance') and i['echeance']<preventif.aujourd_hui().isoformat()]
    if retards_correctifs:st.warning(f"{len(retards_correctifs)} intervention(s) corrective(s) en retard.")
    st.subheader('Activité de maintenance')
    if df.empty:
        st.info('Ajoute une machine, puis déclare une première panne pour démarrer.')
    else:
        a,b=st.columns(2)
        for col,champ,titre in [(a,'statut','Répartition des statuts'),(b,'priorite','Priorités des demandes')]:
            comptes=df[champ].value_counts().rename_axis(champ).reset_index(name='Nombre')
            fig=px.bar(comptes,x=champ,y='Nombre',title=titre,color_discrete_sequence=['#2378bd'])
            fig.update_layout(template='plotly_white',height=310,paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',font=dict(color='#50667b'),margin=dict(l=20,r=20,t=55,b=30))
            col.plotly_chart(fig,width='stretch')
        st.subheader('Dernières demandes')
        st.dataframe(df[['id','code','titre','priorite','statut','technicien','cree_le']].head(10),hide_index=True,width='stretch')
    st.caption('Une demande ouverte ne signifie pas automatiquement que la machine est arrêtée. La disponibilité et le temps d’arrêt ne sont pas encore mesurés.')

elif page in ['Mon compte','Comptes et rôles']:
    comptes.afficher()

elif page=='Badges RFID':
    rfid.afficher()

elif page=='Sauvegardes':
    espaces.sauvegardes()

elif page=='Pièces de rechange':
    espaces.stock(interventions)

elif page=='Maintenance préventive':
    preventif.afficher(machines)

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
            ajouter=st.form_submit_button('Enregistrer la machine',type='primary',disabled=utilisateur['role']!='Responsable')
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
        st.subheader('QR code d’une machine')
        noms_qr={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
        machine_qr=st.selectbox('Équipement pour le QR code',list(noms_qr),format_func=noms_qr.get)
        adresse=st.text_input('Adresse de l’application accessible depuis le téléphone',value='http://localhost:8501')
        st.caption('localhost fonctionne uniquement sur ce PC. Pour un téléphone, utilise une adresse réseau accessible ou un hébergement HTTPS. Le QR code ouvre la fiche après connexion ; il ne contient aucun mot de passe.')
        if st.button('Générer le QR code'):
            try:
                lien,png=documents.qr_machine(machine_qr,adresse)
                st.session_state['qr_machine_image']=(machine_qr,adresse,lien,png)
            except ValueError as e:st.error(str(e))
        qr=st.session_state.get('qr_machine_image')
        if qr and qr[0]==machine_qr and qr[1]==adresse:
            st.image(qr[3],caption=noms_qr[machine_qr],width=240)
            st.code(qr[2])
            st.download_button('Télécharger le QR code PNG',qr[3],f'machine_{machine_qr}_qr.png','image/png')


elif page=='Déclarer une panne':
    st.header('Nouvelle demande d’intervention')
    if not machines:st.info('Ajoute d’abord une machine dans le parc.')
    else:
        choix={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
        fichiers_photos=photos.saisie('declaration')
        with st.form('declaration'):
            machine=st.selectbox('Équipement concerné',list(choix),format_func=choix.get)
            titre=st.text_input('Titre du problème')
            description=st.text_area('Symptômes observés et contexte')
            a,b=st.columns(2)
            priorite=a.selectbox('Priorité',['Basse','Normale','Haute','Urgente'],index=1)
            auteur=b.text_input('Déclarant',value=comptes.acteur(),disabled=True)
            declarer=st.form_submit_button('Créer la demande',type='primary')
        if declarer:
            try:
                images=photos.preparer(fichiers_photos)
                identifiant=m.declarer(machine,titre,description,priorite,auteur,images=images)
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
        st.write('**Échéance :**',intervention.get('echeance') or 'Non définie')
        if intervention['statut']!='Clôturée' and intervention.get('echeance') and intervention['echeance']<preventif.aujourd_hui().isoformat():
            st.warning('Échéance corrective dépassée.')
        if utilisateur['role']=='Responsable' and intervention['statut']!='Clôturée':
            with st.expander('Définir ou modifier l’échéance'):
                with st.form(f'echeance_{identifiant}'):
                    from datetime import date
                    echeance=st.date_input('Date cible de traitement',value=date.fromisoformat(intervention['echeance']) if intervention.get('echeance') else preventif.aujourd_hui())
                    modifier=st.form_submit_button('Enregistrer l’échéance')
                if modifier:
                    extensions.fixer_echeance(identifiant,echeance)
                    terminer('Échéance mise à jour et historisée.')
        statut=intervention['statut']
        peut_agir=(utilisateur['role']=='Responsable' or (utilisateur['role']=='Technicien' and statut in ['Affectée','En cours'] and intervention['technicien']==utilisateur['login']))
        if statut=='Clôturée':st.success('Intervention clôturée. Son historique reste consultable.')
        elif not peut_agir:st.info('Cette étape est réservée au responsable ou au technicien affecté, selon le statut.')
        else:
            fichiers_photos=photos.saisie(f'etape_{identifiant}_{statut}')
            with st.form(f'action_{identifiant}_{statut}'):
                auteur=st.text_input('Compte réalisant l’action',value=comptes.acteur(),disabled=True)
                technicien=diagnostic=actions=''
                duree=0
                if statut=='Signalée':
                    techs={r['login']:r['nom']+' ['+r['login']+']' for r in comptes.techniciens()}
                    technicien=st.selectbox('Technicien à affecter',list(techs),format_func=techs.get)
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
                    images=photos.preparer(fichiers_photos)
                    m.transition(identifiant,statut,cible,auteur,commentaire,technicien,diagnostic,actions,duree,images=images)
                    terminer(f'Intervention n° {identifiant} mise à jour.')
                except ValueError as e:st.error(str(e))
        st.subheader('Journal de l’intervention')
        tableau(m.journal(identifiant))
        photos.galerie(intervention_id=identifiant,cle='intervention')
        documents.bouton_rapport(identifiant,'rapport_intervention')

else:
    st.header('Historique par équipement')
    if not machines:st.info('Le parc est vide.')
    else:
        choix={r['id']:f"{r['code']} · {r['nom']}" for r in machines}
        machine_demandee=st.query_params.get('machine','')
        ids=list(choix)
        index_qr=ids.index(int(machine_demandee)) if machine_demandee.isdigit() and int(machine_demandee) in ids else 0
        machine=st.selectbox('Machine',ids,index=index_qr,format_func=choix.get)
        fiche=next(r for r in machines if r['id']==machine)
        st.write('**Zone :**',fiche['zone'],' · **Criticité :**',fiche['criticite'])
        st.write(fiche['description'] or 'Aucune description technique.')
        lignes=[i for i in interventions if i['machine_id']==machine]
        tableau(lignes)
        if lignes:
            st.download_button('Exporter les interventions CSV',pd.DataFrame(lignes).to_csv(index=False).encode('utf-8-sig'),'historique_maintenance.csv','text/csv')
            identifiant=st.selectbox('Consulter le journal', [i['id'] for i in lignes])
            tableau(m.journal(identifiant))
            photos.galerie(intervention_id=identifiant,cle='historique')
            documents.bouton_rapport(identifiant,'rapport_historique')

st.divider()
st.caption('Maintena · Maintenance industrielle · Horodatages UTC · Sauvegarder maintenance.db pour conserver les données et les photos.')
