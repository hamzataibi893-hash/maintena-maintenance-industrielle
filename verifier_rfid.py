from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone, timedelta
import metier as m
import preventif
import photos
import comptes
import extensions
import rfid


def refuser(action):
    try:action()
    except ValueError:return
    raise AssertionError('Action non autorisée acceptée')


def verifier():
    ancienne=m.BASE
    try:
        with TemporaryDirectory() as d:
            m.BASE=Path(d)/'test.db'
            m.initialiser();preventif.initialiser();photos.initialiser();comptes.initialiser();extensions.initialiser();rfid.initialiser()
            comptes.premier_compte('admin','Responsable','MotDePasseTest123')
            admin=comptes.connexion('admin','MotDePasseTest123');comptes.SESSION.set(admin)
            comptes.creer('tech','Technicien','MotDePasseTech123','Technicien')
            identifiant=next(u['id'] for u in comptes.liste() if u['login']=='tech')
            rfid.associer(identifiant,'11:22:33:44','123456','MotDePasseTest123')
            assert rfid.connexion('FFFFFFFF','123456') is None
            assert rfid.connexion('11223344','000000') is None
            token=rfid.connexion('11 22 33 44','123456')
            assert comptes.utilisateur(token)['role']=='Technicien'
            comptes.SESSION.set(token)
            refuser(lambda:rfid.associer(identifiant,'11223344','123456','MotDePasseTech123'))
            comptes.SESSION.set(admin)
            refuser(lambda:rfid.associer(identifiant,'11223344','123','MotDePasseTest123'))
            refuser(lambda:rfid.associer(comptes.utilisateur(admin)['id'],'11223344','123456','MotDePasseTest123'))
            for _ in range(5):assert rfid.connexion('11223344','000000') is None
            assert rfid.connexion('11223344','123456') is None
            with m.connecter() as con:
                con.execute('UPDATE utilisateurs SET bloque_jusque=? WHERE id=?',((datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(),identifiant))
            assert rfid.connexion('11223344','123456')
            rfid.associer(identifiant,'AABBCCDD','654321','MotDePasseTest123')
            assert comptes.utilisateur(token) is None
            assert rfid.connexion('11223344','123456') is None
            token=rfid.connexion('AABBCCDD','654321');assert token
            sauvegarde=extensions.sauvegarder()
            extensions.verifier_sauvegarde(sauvegarde)
            badge=rfid.liste()[0]['id'];rfid.revoquer(badge)
            assert comptes.utilisateur(token) is None
            assert rfid.connexion('AABBCCDD','654321') is None
            assert comptes.connexion('tech','MotDePasseTech123')
            rfid.associer(identifiant,'AABBCCDD','654321','MotDePasseTest123')
            from streamlit.testing.v1 import AppTest
            at=AppTest.from_file(str(Path(__file__).parent/'app.py')).run(timeout=60)
            at.radio[0].set_value('Badge RFID + PIN').run()
            at.text_input[0].set_value('AABBCCDD')
            at.text_input[1].set_value('654321')
            next(b for b in at.button if b.label=='Se connecter').click().run(timeout=60)
            assert not at.exception,str(at.exception)
            assert comptes.utilisateur(at.session_state['jeton'])['login']=='tech'
            assert 'Badges RFID' not in at.sidebar.radio[0].options
            at=AppTest.from_file(str(Path(__file__).parent/'app.py')).run(timeout=60)
            at.session_state['jeton']=admin
            at.run(timeout=60)
            at.sidebar.radio[0].set_value('Badges RFID')
            at.run(timeout=60)
            assert not at.exception,str(at.exception)
            print('OK : badge + PIN, rôle conservé, blocage, remplacement, révocation, sauvegarde et connexion par l’interface.')
    finally:
        m.BASE=ancienne;comptes.SESSION.set(None)


if __name__=='__main__':verifier()
