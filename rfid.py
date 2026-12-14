"""Connexion RFID + PIN pour lecteur USB en mode clavier (HID)."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timezone, timedelta
import comptes
import metier as m


def initialiser():
    with m.connecter() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS badges_rfid (
          id INTEGER PRIMARY KEY, utilisateur_id INTEGER UNIQUE NOT NULL REFERENCES utilisateurs(id),
          badge_hash TEXT UNIQUE NOT NULL, suffixe TEXT NOT NULL,
          sel TEXT NOT NULL, pin_hash TEXT NOT NULL, actif INTEGER NOT NULL DEFAULT 1,
          cree_le TEXT NOT NULL, cree_par TEXT NOT NULL)''')


def normaliser(valeur):
    # Accepte les identifiants hexadécimaux et les sorties numériques HID.
    uid=re.sub(r'[\s:\-]','',valeur).upper()
    if not re.fullmatch(r'[0-9A-F]{4,40}',uid):
        raise ValueError('Numéro de badge attendu : 4 à 40 caractères hexadécimaux ou numériques.')
    return uid


def associer(utilisateur_id,numero,pin,mot_de_passe):
    responsable=comptes.exiger('Responsable')
    uid=normaliser(numero)
    if not re.fullmatch(r'[0-9]{6,12}',pin):
        raise ValueError('Choisis un PIN personnel de 6 à 12 chiffres.')
    with m.connecter() as con:
        con.execute('BEGIN IMMEDIATE')
        administrateur=con.execute('SELECT * FROM utilisateurs WHERE id=?',(responsable['id'],)).fetchone()
        if not hmac.compare_digest(comptes.empreinte(mot_de_passe,administrateur['sel']),administrateur['empreinte']):
            raise ValueError('Mot de passe du responsable incorrect.')
        cible=con.execute('SELECT * FROM utilisateurs WHERE id=? AND actif=1',(utilisateur_id,)).fetchone()
        if not cible:raise ValueError('Choisis un compte actif.')
        digest=hashlib.sha256(uid.encode()).hexdigest()
        deja=con.execute('SELECT utilisateur_id FROM badges_rfid WHERE badge_hash=?',(digest,)).fetchone()
        if deja and deja['utilisateur_id']!=utilisateur_id:
            raise ValueError('Ce badge est déjà associé à un autre compte.')
        sel=secrets.token_hex(16)
        con.execute('''INSERT INTO badges_rfid
          (utilisateur_id,badge_hash,suffixe,sel,pin_hash,cree_le,cree_par)
          VALUES (?,?,?,?,?,?,?) ON CONFLICT(utilisateur_id) DO UPDATE SET
          badge_hash=excluded.badge_hash,suffixe=excluded.suffixe,sel=excluded.sel,
          pin_hash=excluded.pin_hash,actif=1,cree_le=excluded.cree_le,cree_par=excluded.cree_par''',
          (utilisateur_id,digest,uid[-4:],sel,comptes.empreinte(pin,sel),m.maintenant(),responsable['login']))
        # Remplacement de badge : les anciennes sessions de ce compte sont révoquées.
        con.execute('DELETE FROM sessions WHERE utilisateur_id=?',(utilisateur_id,))
        con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',
                    (m.maintenant(),responsable['login'],'Association RFID',cible['login']))


def connexion(numero,pin):
    try:uid=normaliser(numero)
    except ValueError:uid='INVALIDE'
    maintenant=datetime.now(timezone.utc);token=None
    with m.connecter() as con:
        badge=con.execute('''SELECT b.*,u.actif AS compte_actif,u.echecs,u.bloque_jusque
             FROM badges_rfid b JOIN utilisateurs u ON u.id=b.utilisateur_id WHERE b.badge_hash=?''',
             (hashlib.sha256(uid.encode()).hexdigest(),)).fetchone()
        correct=hmac.compare_digest(comptes.empreinte(pin,badge['sel'] if badge else '00'*16),badge['pin_hash'] if badge else '0'*64)
        bloque=badge and badge['bloque_jusque'] and datetime.fromisoformat(badge['bloque_jusque'])>maintenant
        if badge and badge['actif'] and badge['compte_actif'] and not bloque and correct:
            token=secrets.token_urlsafe(32)
            con.execute('INSERT INTO sessions VALUES (?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),badge['utilisateur_id'],(maintenant+timedelta(hours=8)).isoformat()))
            con.execute('UPDATE utilisateurs SET echecs=0,bloque_jusque=NULL WHERE id=?',(badge['utilisateur_id'],))
            con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',
                        (m.maintenant(),str(badge['utilisateur_id']),'Connexion RFID','Badge + PIN validés'))
        elif badge and not bloque:
            echecs=badge['echecs']+1
            con.execute('UPDATE utilisateurs SET echecs=?,bloque_jusque=? WHERE id=?',
                        (0 if echecs>=5 else echecs,(maintenant+timedelta(minutes=5)).isoformat() if echecs>=5 else None,badge['utilisateur_id']))
    return token


def liste():
    comptes.exiger('Responsable')
    with m.connecter() as con:
        return [dict(r) for r in con.execute('''SELECT b.id,b.utilisateur_id,u.login,u.nom,u.role,b.suffixe,b.actif,b.cree_le
              FROM badges_rfid b JOIN utilisateurs u ON u.id=b.utilisateur_id ORDER BY u.login''')]


def revoquer(identifiant):
    responsable=comptes.exiger('Responsable')
    with m.connecter() as con:
        b=con.execute('SELECT * FROM badges_rfid WHERE id=?',(identifiant,)).fetchone()
        if not b:raise ValueError('Badge introuvable.')
        con.execute('UPDATE badges_rfid SET actif=0 WHERE id=?',(identifiant,))
        con.execute('DELETE FROM sessions WHERE utilisateur_id=?',(b['utilisateur_id'],))
        con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',
                    (m.maintenant(),responsable['login'],'Révocation RFID',str(b['utilisateur_id'])))


def afficher():
    import streamlit as st
    import pandas as pd
    responsable=comptes.exiger('Responsable')
    st.header('Badges RFID')
    st.caption('Lecteur USB en mode clavier : clique dans le champ badge, puis passe le badge. La compatibilité avec un lecteur série, PC/SC ou ESP32 exige une liaison distincte.')
    st.info('Le badge identifie le collaborateur ; le PIN personnel confirme la connexion. Aucun matériel n’est nécessaire pour tester la saisie manuelle.')
    utilisateurs=[u for u in comptes.liste() if u['actif']]
    choix={u['id']:f"{u['nom']} [{u['login']}] · {u['role']}" for u in utilisateurs}
    with st.form('associer_rfid',clear_on_submit=True,enter_to_submit=False):
        identifiant=st.selectbox('Compte à associer',list(choix),format_func=choix.get)
        numero=st.text_input('Scanner le badge ici',type='password')
        pin=st.text_input('PIN du badge (6 à 12 chiffres)',type='password')
        confirmation=st.text_input('Confirmer le PIN',type='password')
        mdp=st.text_input('Ton mot de passe responsable',type='password')
        envoyer=st.form_submit_button('Associer le badge',type='primary')
    if envoyer:
        try:
            if pin!=confirmation:raise ValueError('Les PIN ne correspondent pas.')
            associer(identifiant,numero,pin,mdp)
            st.session_state['confirmation']='Badge associé. Le collaborateur peut utiliser « Badge RFID + PIN » à la connexion.'
            st.rerun()
        except ValueError as e:st.error(str(e))
    lignes=liste()
    if lignes:
        st.dataframe(pd.DataFrame(lignes),hide_index=True,width='stretch')
        candidats={b['id']:b['login']+' · …'+b['suffixe'] for b in lignes if b['actif']}
        if candidats:
            selection=st.selectbox('Badge à révoquer',list(candidats),format_func=candidats.get)
            if st.button('Révoquer ce badge'):
                revoquer(selection);st.rerun()
    else:st.info('Aucun badge associé pour le moment.')
    st.caption('Un badge actif par compte. L’association d’un nouveau badge remplace le précédent. Révocation ou remplacement : sessions du compte invalidées. L’identifiant/mot de passe reste disponible.')
