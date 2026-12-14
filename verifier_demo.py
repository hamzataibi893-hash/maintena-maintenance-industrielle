from tempfile import TemporaryDirectory
from pathlib import Path
import metier as m
import comptes
import preventif
import photos
import extensions
import rfid
import preparer_demo
import demonstration
import documents_maintenance


def verifier():
    ancienne=m.BASE
    try:
        with TemporaryDirectory() as d:
            m.BASE=Path(d)/'test.db'
            m.initialiser();preventif.initialiser();photos.initialiser();comptes.initialiser();extensions.initialiser();rfid.initialiser()
            comptes.premier_compte('admin','Compte test','MotDePasseTest123')
            token=comptes.connexion('admin','MotDePasseTest123');comptes.SESSION.set(token)
            m.ajouter_machine('EXISTANTE','Machine existante','Atelier','Moyenne','À conserver')
            ancien=m.declarer(1,'Demande existante','À conserver','Normale','Test')
            resultat=preparer_demo.importer_local();assert not resultat['deja_present']
            assert preparer_demo.importer_local()['deja_present']
            with m.connecter() as con:
                assert con.execute('PRAGMA foreign_key_check').fetchone() is None
                assert con.execute('SELECT COUNT(*) FROM machines').fetchone()[0]==13
                assert con.execute('SELECT COUNT(*) FROM interventions').fetchone()[0]==24
                assert con.execute('SELECT COUNT(*) FROM utilisateurs').fetchone()[0]==1
                assert con.execute('SELECT titre FROM interventions WHERE id=?',(ancien,)).fetchone()[0]=='Demande existante'
                assert con.execute('SELECT MIN(stock) FROM pieces').fetchone()[0]>=0
                for p in con.execute('SELECT * FROM pieces'):
                    total=con.execute('SELECT SUM(quantite) FROM mouvements_stock WHERE piece_id=?',(p['id'],)).fetchone()[0]
                    assert total==p['stock']
                assert {r[0] for r in con.execute("SELECT DISTINCT statut FROM interventions WHERE titre LIKE '[DÉMO]%'")}==set(m.ETATS)
            assert demonstration.present()
            assert any(p['etat']=='En retard' for p in preventif.plans())
            assert any(p['etat']=='À faire aujourd’hui' for p in preventif.plans())
            cloturee=next(i for i in m.donnees()[1] if i['titre'].startswith('[DÉMO]') and i['statut']=='Clôturée')
            assert documents_maintenance.rapport_intervention(cloturee['id']).startswith(b'%PDF')
            from streamlit.testing.v1 import AppTest
            at=AppTest.from_file(str(Path(__file__).parent/'app.py')).run(timeout=60)
            at.session_state['jeton']=token;at.run(timeout=60)
            for page in ['Tableau de bord','Parc machines','Interventions','Maintenance préventive','Pièces de rechange','Historique']:
                at.sidebar.radio[0].set_value(page).run(timeout=60)
                assert not at.exception,str(at.exception)
            sauvegarde=extensions.sauvegarder();extensions.verifier_sauvegarde(sauvegarde)
            print('OK : données existantes conservées, import idempotent, cinq statuts, stock cohérent, préventif, rapport PDF, six écrans et sauvegarde.')
    finally:
        m.BASE=ancienne;comptes.SESSION.set(None)


if __name__=='__main__':verifier()
