"""Vérifications isolées : aucune modification de maintenance.db."""
from pathlib import Path
from io import BytesIO
from tempfile import TemporaryDirectory
from datetime import timedelta
import sqlite3
from PIL import Image
import metier as m
import preventif
import photos
import comptes
import extensions as x
import rfid
import documents_maintenance as documents


def refuser(action):
    try:action()
    except ValueError:return
    raise AssertionError('Action non autorisée acceptée')


def verifier():
    ancienne=m.BASE
    try:
        with TemporaryDirectory() as d:
            m.BASE=Path(d)/'maintenance.db'
            m.initialiser();preventif.initialiser();photos.initialiser();comptes.initialiser();x.initialiser();rfid.initialiser()
            comptes.premier_compte('admin','Responsable test','MotDePasseTest123')
            refuser(lambda:comptes.premier_compte('autre','Autre','AutreMotDePasse123'))
            admin=comptes.connexion('admin','MotDePasseTest123');assert admin
            comptes.SESSION.set(admin)
            comptes.creer('tech','Technicien test','MotDePasseTech123','Technicien')
            comptes.creer('agent','Opérateur test','MotDePasseAgent123','Opérateur')
            m.ajouter_machine('PRESSE-001','Presse hydraulique','Atelier A','Élevée','Contrôle hydraulique')
            agent=comptes.connexion('agent','MotDePasseAgent123');comptes.SESSION.set(agent)
            refuser(lambda:m.ajouter_machine('X','X','X','Faible',''))
            flux=BytesIO();Image.new('RGB',(800,400),'#cadff2').save(flux,format='PNG');flux.name='preuve_test.png'
            images=photos.preparer([flux])
            identifiant=m.declarer(1,'Fuite au vérin','Fuite constatée sur le joint.','Haute','Nom falsifié',images)
            intervention=m.donnees()[1][0]
            assert intervention['declarant']=='Opérateur test [agent]'
            assert intervention['echeance']
            refuser(lambda:x.fixer_echeance(identifiant,preventif.aujourd_hui()))
            refuser(lambda:m.transition(identifiant,'Signalée','Affectée','Agent',technicien='tech'))
            comptes.SESSION.set(admin)
            x.fixer_echeance(identifiant,preventif.aujourd_hui()-timedelta(days=1))
            m.transition(identifiant,'Signalée','Affectée','Faux',technicien='tech',images=images)
            x.creer_piece('JOINT-01','Joint hydraulique','pièce',2)
            x.mouvement(1,5,'Réception BL-01')
            tech=comptes.connexion('tech','MotDePasseTech123');comptes.SESSION.set(tech)
            m.transition(identifiant,'Affectée','En cours','Faux',images=images)
            x.mouvement(1,-2,'Remplacement des joints',identifiant)
            refuser(lambda:x.mouvement(1,-20,'Stock insuffisant',identifiant))
            assert x.stock()[0]['stock']==3
            refuser(lambda:x.mouvement(1,1,'Entrée non autorisée'))
            m.transition(identifiant,'En cours','À valider','Faux',diagnostic='Joint détérioré',actions='Remplacement et contrôle de fuite',duree=45,images=images)
            refuser(lambda:m.transition(identifiant,'À valider','Clôturée','Faux',commentaire='Validation non autorisée'))
            comptes.SESSION.set(admin)
            m.transition(identifiant,'À valider','En cours','Faux',commentaire='Reprendre le contrôle')
            comptes.SESSION.set(tech)
            m.transition(identifiant,'En cours','À valider','Faux',diagnostic='Joint détérioré',actions='Contrôle complémentaire conforme',duree=60)
            comptes.SESSION.set(admin)
            m.transition(identifiant,'À valider','Clôturée','Faux',commentaire='Remise en service validée',images=images)
            assert len(photos.lister(intervention_id=identifiant))==5
            lien,png=documents.qr_machine(1,'https://maintenance.example/app')
            assert lien=='https://maintenance.example/app?machine=1' and png.startswith(b'\x89PNG')
            pdf=documents.rapport_intervention(identifiant)
            qa=Path(__file__).parent/'verification';qa.mkdir(exist_ok=True)
            (qa/'rapport_exemple.pdf').write_bytes(pdf)
            plan=preventif.creer(1,'Contrôle préventif','Contrôler l’étanchéité','Responsable test',30,preventif.aujourd_hui())
            preventif.realiser(plan,preventif.aujourd_hui().isoformat(),preventif.aujourd_hui(),'Faux','Contrôle réalisé',20,'Conforme',images)
            sauvegarde=x.sauvegarder()
            resume=x.verifier_sauvegarde(sauvegarde)
            assert resume['photos_maintenance']==6
            refuser(lambda:x.verifier_sauvegarde(b'pas une base'))
            m.ajouter_machine('M-EXTRA','À retirer par restauration','Atelier','Faible','')
            avant=x.restaurer(sauvegarde,'MotDePasseTest123')
            assert avant.exists() and len(m.donnees()[0])==1
            assert comptes.utilisateur(admin) is None
            admin=comptes.connexion('admin','MotDePasseTest123');comptes.SESSION.set(admin)
            assert len(photos.lister(intervention_id=identifiant))==5
            # Vérification des écrans avec une session authentifiée.
            from streamlit.testing.v1 import AppTest
            at=AppTest.from_file(str(Path(__file__).parent/'app.py')).run(timeout=60)
            assert not at.exception,str(at.exception)
            at.session_state['jeton']=admin;at.run(timeout=60)
            for page in at.sidebar.radio[0].options:
                at.sidebar.radio[0].set_value(page).run(timeout=60)
                assert not at.exception,str(at.exception)
            at.sidebar.radio[0].set_value('Interventions').run()
            at.multiselect[0].set_value(m.ETATS).run()
            assert not at.exception,str(at.exception)
            # La session d'un opérateur n'offre pas les écrans administrateur.
            agent=comptes.connexion('agent','MotDePasseAgent123')
            at.session_state['jeton']=agent
            at.session_state['navigation']='Tableau de bord'
            at.run(timeout=60)
            assert 'Sauvegardes' not in at.sidebar.radio[0].options
            assert 'Comptes et rôles' not in at.sidebar.radio[0].options
            assert not at.exception,str(at.exception)
            print('OK : rôles et auteur authentifié, cycle correctif, échéances, stock, photos, QR, PDF, préventif, sauvegarde/restauration et écrans.')
    finally:
        m.BASE=ancienne;comptes.SESSION.set(None)


if __name__=='__main__':verifier()
