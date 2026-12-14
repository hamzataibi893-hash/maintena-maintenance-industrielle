"""Comptes locaux, sessions expirables et contrôles des rôles."""
import hashlib
import hmac
import secrets
import re
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta
import metier as m

SESSION=ContextVar('session_maintena',default=None)
ROLES=['Opérateur','Technicien','Responsable']


def initialiser():
    with m.connecter() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS utilisateurs (
          id INTEGER PRIMARY KEY, login TEXT UNIQUE NOT NULL, nom TEXT NOT NULL,
          role TEXT NOT NULL, sel TEXT NOT NULL, empreinte TEXT NOT NULL,
          actif INTEGER NOT NULL DEFAULT 1, echecs INTEGER NOT NULL DEFAULT 0,
          bloque_jusque TEXT, cree_le TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (
          jeton_hash TEXT PRIMARY KEY, utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id),
          expire_le TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit_application (
          id INTEGER PRIMARY KEY,date_utc TEXT NOT NULL,auteur TEXT NOT NULL,
          action TEXT NOT NULL,detail TEXT NOT NULL);
        ''')


def empreinte(mot_de_passe,sel):
    return hashlib.pbkdf2_hmac('sha256',mot_de_passe.encode(),bytes.fromhex(sel),600000).hex()


def verifier_champs(login,nom,mot_de_passe,role):
    login=login.strip().lower()
    if not re.fullmatch(r'[a-z0-9_.-]{3,40}',login):
        raise ValueError('Identifiant : 3 à 40 lettres minuscules, chiffres, points, tirets ou underscores.')
    if not nom.strip() or len(mot_de_passe)<10 or len(mot_de_passe)>256:
        raise ValueError('Nom obligatoire ; mot de passe entre 10 et 256 caractères.')
    if role not in ROLES:raise ValueError('Rôle invalide.')
    return login


def premier_compte(login,nom,mot_de_passe):
    login=verifier_champs(login,nom,mot_de_passe,'Responsable')
    sel=secrets.token_hex(16)
    with m.connecter() as con:
        con.execute('BEGIN IMMEDIATE')
        if con.execute('SELECT COUNT(*) FROM utilisateurs').fetchone()[0]:
            raise ValueError('Le compte initial existe déjà.')
        con.execute('INSERT INTO utilisateurs(login,nom,role,sel,empreinte,cree_le) VALUES (?,?,?,?,?,?)',
                    (login,nom.strip(),'Responsable',sel,empreinte(mot_de_passe,sel),m.maintenant()))


def connexion(login,mot_de_passe):
    maintenant=datetime.now(timezone.utc)
    token=None
    with m.connecter() as con:
        u=con.execute('SELECT * FROM utilisateurs WHERE login=?',(login.strip().lower(),)).fetchone()
        bloque=u and u['bloque_jusque'] and datetime.fromisoformat(u['bloque_jusque'])>maintenant
        # Même dérivation pour un identifiant inconnu afin de limiter la différence de temps.
        valide=hmac.compare_digest(empreinte(mot_de_passe,u['sel'] if u else '00'*16),u['empreinte'] if u else '0'*64)
        if u and u['actif'] and not bloque and valide:
            token=secrets.token_urlsafe(32)
            con.execute('UPDATE utilisateurs SET echecs=0,bloque_jusque=NULL WHERE id=?',(u['id'],))
            con.execute('INSERT INTO sessions VALUES (?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),u['id'],(maintenant+timedelta(hours=8)).isoformat()))
        elif u and not bloque:
            echecs=u['echecs']+1
            con.execute('UPDATE utilisateurs SET echecs=?,bloque_jusque=? WHERE id=?',(0 if echecs>=5 else echecs,(maintenant+timedelta(minutes=5)).isoformat() if echecs>=5 else None,u['id']))
    return token


def utilisateur(token=None):
    token=token or SESSION.get()
    if not token:return None
    with m.connecter() as con:
        row=con.execute('''SELECT u.id,u.login,u.nom,u.role FROM sessions s JOIN utilisateurs u ON u.id=s.utilisateur_id
            WHERE s.jeton_hash=? AND s.expire_le>? AND u.actif=1''',
            (hashlib.sha256(token.encode()).hexdigest(),datetime.now(timezone.utc).isoformat())).fetchone()
    return dict(row) if row else None


def exiger(*roles):
    u=utilisateur()
    if not u:raise ValueError('Connecte-toi pour réaliser cette action.')
    if roles and u['role'] not in roles:raise ValueError('Ton rôle ne permet pas cette action.')
    return u


def acteur():
    u=exiger()
    return f"{u['nom']} [{u['login']}]"


def deconnexion(token):
    with m.connecter() as con:
        con.execute('DELETE FROM sessions WHERE jeton_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
    SESSION.set(None)


def liste():
    exiger('Responsable')
    with m.connecter() as con:
        return [dict(r) for r in con.execute('SELECT id,login,nom,role,actif,cree_le FROM utilisateurs ORDER BY login')]


def techniciens():
    exiger()
    with m.connecter() as con:
        return [dict(r) for r in con.execute("SELECT id,login,nom FROM utilisateurs WHERE actif=1 AND role IN ('Technicien','Responsable') ORDER BY nom")]


def creer(login,nom,mot_de_passe,role):
    u=exiger('Responsable');login=verifier_champs(login,nom,mot_de_passe,role)
    sel=secrets.token_hex(16)
    with m.connecter() as con:
        con.execute('INSERT INTO utilisateurs(login,nom,role,sel,empreinte,cree_le) VALUES (?,?,?,?,?,?)',
                    (login,nom.strip(),role,sel,empreinte(mot_de_passe,sel),m.maintenant()))
        con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',(m.maintenant(),u['login'],'Création de compte',login+' / '+role))


def desactiver(identifiant):
    u=exiger('Responsable')
    if identifiant==u['id']:raise ValueError('Tu ne peux pas désactiver ton propre compte.')
    with m.connecter() as con:
        con.execute('UPDATE utilisateurs SET actif=0 WHERE id=?',(identifiant,))
        con.execute('DELETE FROM sessions WHERE utilisateur_id=?',(identifiant,))
        con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',(m.maintenant(),u['login'],'Désactivation de compte',str(identifiant)))


def changer_mot_de_passe(ancien,nouveau):
    u=exiger()
    verifier_champs(u['login'],u['nom'],nouveau,u['role'])
    with m.connecter() as con:
        r=con.execute('SELECT * FROM utilisateurs WHERE id=?',(u['id'],)).fetchone()
        if not hmac.compare_digest(empreinte(ancien,r['sel']),r['empreinte']):raise ValueError('Mot de passe actuel incorrect.')
        sel=secrets.token_hex(16)
        con.execute('UPDATE utilisateurs SET sel=?,empreinte=? WHERE id=?',(sel,empreinte(nouveau,sel),u['id']))
        con.execute('DELETE FROM sessions WHERE utilisateur_id=?',(u['id'],))


def portail():
    import streamlit as st
    SESSION.set(None)
    u=utilisateur(st.session_state.get('jeton'))
    if u:
        SESSION.set(st.session_state['jeton'])
        return u
    with m.connecter() as con:
        vide=con.execute('SELECT COUNT(*) FROM utilisateurs').fetchone()[0]==0
    st.title('Maintena — Connexion')
    if vide:
        st.info('Première utilisation : crée ton compte responsable. Aucun mot de passe n’est prédéfini.')
        with st.form('premier_compte'):
            login=st.text_input('Identifiant')
            nom=st.text_input('Nom complet')
            mdp=st.text_input('Mot de passe (10 caractères minimum)',type='password')
            confirmation=st.text_input('Confirmer le mot de passe',type='password')
            envoyer=st.form_submit_button('Créer mon compte responsable',type='primary')
        if envoyer:
            try:
                if mdp!=confirmation:raise ValueError('Les mots de passe ne correspondent pas.')
                premier_compte(login,nom,mdp)
                st.rerun()
            except ValueError as e:st.error(str(e))
    else:
        mode=st.radio('Mode de connexion',['Identifiant et mot de passe','Badge RFID + PIN'],horizontal=True)
        with st.form('connexion',clear_on_submit=True,enter_to_submit=False):
            if mode=='Badge RFID + PIN':
                st.caption('Clique dans le champ badge, passe le badge sur ton lecteur USB clavier, puis saisis ton PIN et clique sur Se connecter.')
                login=st.text_input('Scanner le badge ici',type='password')
                mdp=st.text_input('PIN personnel',type='password')
            else:
                login=st.text_input('Identifiant')
                mdp=st.text_input('Mot de passe',type='password')
            envoyer=st.form_submit_button('Se connecter',type='primary')
        if envoyer:
            if mode=='Badge RFID + PIN':
                import rfid
                token=rfid.connexion(login,mdp)
            else:
                token=connexion(login,mdp)
            if token:
                st.session_state['jeton']=token;st.rerun()
            else:st.error('Connexion refusée. Vérifie tes identifiants ; après 5 échecs, attends 5 minutes.')
    st.stop()


def afficher():
    import streamlit as st
    import pandas as pd
    u=exiger()
    st.header('Comptes et accès')
    with st.expander('Changer mon mot de passe'):
        with st.form('changer_mdp'):
            ancien=st.text_input('Mot de passe actuel',type='password')
            nouveau=st.text_input('Nouveau mot de passe',type='password')
            envoyer=st.form_submit_button('Changer mon mot de passe')
        if envoyer:
            try:
                changer_mot_de_passe(ancien,nouveau)
                st.session_state.clear();st.rerun()
            except ValueError as e:st.error(str(e))
    if u['role']!='Responsable':return
    st.dataframe(pd.DataFrame(liste()),hide_index=True,width='stretch')
    with st.form('creer_compte'):
        login=st.text_input('Nouvel identifiant')
        nom=st.text_input('Nom du collaborateur')
        role=st.selectbox('Rôle',ROLES)
        mdp=st.text_input('Mot de passe initial',type='password')
        envoyer=st.form_submit_button('Créer le compte')
    if envoyer:
        try:creer(login,nom,mdp,role);st.rerun()
        except ValueError as e:st.error(str(e))
        except Exception as e:
            import sqlite3
            if isinstance(e,sqlite3.IntegrityError):st.error('Cet identifiant existe déjà.')
            else:raise
    candidats=[r for r in liste() if r['actif'] and r['id']!=u['id']]
    if candidats:
        choix={r['id']:r['login'] for r in candidats}
        selection=st.selectbox('Compte à désactiver',list(choix),format_func=choix.get)
        if st.button('Désactiver ce compte'):
            desactiver(selection);st.rerun()
    st.caption('Les noms des anciens enregistrements restent conservés. Les nouvelles actions utilisent le compte connecté. Sessions de 8 heures.')
