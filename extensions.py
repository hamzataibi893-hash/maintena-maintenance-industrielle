"""Échéances correctives, stock et sauvegardes cohérentes SQLite."""
from pathlib import Path
from datetime import datetime, timedelta, date
import os
import sqlite3
import tempfile
import secrets
import metier as m
import comptes
import preventif


def initialiser():
    with m.connecter() as con:
        colonnes={r['name'] for r in con.execute('PRAGMA table_info(interventions)')}
        if 'echeance' not in colonnes:con.execute('ALTER TABLE interventions ADD COLUMN echeance TEXT')
        con.executescript('''
        CREATE TABLE IF NOT EXISTS pieces (
          id INTEGER PRIMARY KEY,reference TEXT UNIQUE NOT NULL,designation TEXT NOT NULL,
          unite TEXT NOT NULL,stock INTEGER NOT NULL DEFAULT 0 CHECK(stock>=0),
          seuil INTEGER NOT NULL CHECK(seuil>=0));
        CREATE TABLE IF NOT EXISTS mouvements_stock (
          id INTEGER PRIMARY KEY,piece_id INTEGER NOT NULL REFERENCES pieces(id),
          intervention_id INTEGER REFERENCES interventions(id),
          quantite INTEGER NOT NULL CHECK(quantite!=0),date_utc TEXT NOT NULL,
          auteur TEXT NOT NULL,motif TEXT NOT NULL);
        ''')


def fixer_echeance(identifiant,echeance):
    u=comptes.exiger('Responsable')
    echeance=date.fromisoformat(str(echeance))
    with m.connecter() as con:
        r=con.execute('SELECT statut FROM interventions WHERE id=?',(identifiant,)).fetchone()
        if not r or r['statut']=='Clôturée':raise ValueError('Intervention absente ou déjà clôturée.')
        con.execute('UPDATE interventions SET echeance=?,modifie_le=? WHERE id=?',(echeance.isoformat(),m.maintenant(),identifiant))
        con.execute('INSERT INTO evenements(intervention_id,date_utc,auteur,action,commentaire) VALUES (?,?,?,?,?)',
                    (identifiant,m.maintenant(),comptes.acteur(),'Échéance modifiée',echeance.isoformat()))


def echeance_par_defaut(priorite):
    return (preventif.aujourd_hui()+timedelta(days={'Urgente':0,'Haute':1,'Normale':7,'Basse':30}.get(priorite,7))).isoformat()


def creer_piece(reference,designation,unite,seuil):
    comptes.exiger('Responsable')
    if not reference.strip() or not designation.strip() or not unite.strip() or seuil<0:
        raise ValueError('Référence, désignation, unité et seuil positif ou nul requis.')
    with m.connecter() as con:
        con.execute('INSERT INTO pieces(reference,designation,unite,seuil) VALUES (?,?,?,?)',(reference.strip().upper(),designation.strip(),unite.strip(),int(seuil)))


def stock():
    comptes.exiger()
    with m.connecter() as con:return [dict(r) for r in con.execute('SELECT * FROM pieces ORDER BY reference')]


def mouvement(piece_id,quantite,motif,intervention_id=None):
    u=comptes.exiger('Technicien','Responsable')
    if not isinstance(quantite,int) or not quantite or not motif.strip():raise ValueError('Quantité entière non nulle et motif obligatoires.')
    if quantite>0:comptes.exiger('Responsable')
    if quantite<0 and intervention_id is None:raise ValueError('Associe la consommation à une intervention.')
    with m.connecter() as con:
        con.execute('BEGIN IMMEDIATE')
        if intervention_id is not None:
            i=con.execute('SELECT * FROM interventions WHERE id=?',(intervention_id,)).fetchone()
            if not i or i['statut']!='En cours':raise ValueError('Les pièces sont consommées uniquement sur une intervention en cours.')
            if u['role']=='Technicien' and i['technicien']!=u['login']:raise ValueError('Cette intervention ne t’est pas affectée.')
        p=con.execute('SELECT * FROM pieces WHERE id=?',(piece_id,)).fetchone()
        if not p or p['stock']+quantite<0:raise ValueError('Stock disponible insuffisant.')
        con.execute('UPDATE pieces SET stock=stock+? WHERE id=?',(quantite,piece_id))
        con.execute('INSERT INTO mouvements_stock(piece_id,intervention_id,quantite,date_utc,auteur,motif) VALUES (?,?,?,?,?,?)',
                    (piece_id,intervention_id,quantite,m.maintenant(),comptes.acteur(),motif.strip()))


def mouvements(identifiant=None):
    comptes.exiger()
    with m.connecter() as con:
        sql='''SELECT s.*,p.reference,p.designation FROM mouvements_stock s JOIN pieces p ON p.id=s.piece_id'''
        params=()
        if identifiant is not None:sql+=' WHERE intervention_id=?';params=(identifiant,)
        return [dict(r) for r in con.execute(sql+' ORDER BY s.id DESC',params)]


def sauvegarder():
    comptes.exiger('Responsable')
    with tempfile.TemporaryDirectory() as d:
        cible=Path(d)/'maintenance.db'
        with m.connecter() as source:
            dest=sqlite3.connect(cible)
            try:
                source.backup(dest)
                dest.execute('DELETE FROM sessions');dest.commit()
            finally:dest.close()
        return cible.read_bytes()


def schema(con):
    tables=[r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {t:[tuple(r) for r in con.execute(f'PRAGMA table_info("{t}")')] for t in tables}


def verifier_sauvegarde(contenu):
    comptes.exiger('Responsable')
    if not contenu.startswith(b'SQLite format 3\x00') or len(contenu)>200*1024*1024:
        raise ValueError('Sauvegarde SQLite invalide ou supérieure à 200 Mo.')
    with tempfile.TemporaryDirectory() as d:
        chemin=Path(d)/'controle.db';chemin.write_bytes(contenu)
        c=sqlite3.connect(chemin)
        try:
            c.execute('PRAGMA trusted_schema=OFF')
            if c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]:raise ValueError('Sauvegarde contenant des objets non autorisés.')
            if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Base endommagée.')
            with m.connecter() as actuelle:
                # Comparaison sans row_factory spécifique.
                attendu={k:[tuple(r) for r in v] for k,v in schema(actuelle).items()}
            if schema(c)!=attendu:raise ValueError('Le schéma de cette sauvegarde ne correspond pas à la version actuelle.')
            if c.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Liens incohérents dans la sauvegarde.')
            if not c.execute("SELECT COUNT(*) FROM utilisateurs WHERE role='Responsable' AND actif=1").fetchone()[0]:raise ValueError('La sauvegarde ne contient aucun responsable actif.')
            return {t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ['machines','interventions','photos_maintenance','utilisateurs']}
        except sqlite3.DatabaseError as e:raise ValueError('Fichier SQLite illisible.') from e
        finally:c.close()


def restaurer(contenu,mot_de_passe):
    u=comptes.exiger('Responsable')
    with m.connecter() as con:
        r=con.execute('SELECT * FROM utilisateurs WHERE id=?',(u['id'],)).fetchone()
        import hmac
        if not hmac.compare_digest(comptes.empreinte(mot_de_passe,r['sel']),r['empreinte']):raise ValueError('Mot de passe actuel incorrect.')
    verifier_sauvegarde(contenu)
    racine=m.BASE.parent
    dossier=racine/'sauvegardes';dossier.mkdir(exist_ok=True)
    avant=dossier/f'avant_restauration_{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(3)}.db'
    with m.DB_LOCK:
        with m.connecter() as source:
            dest=sqlite3.connect(avant)
            try:source.backup(dest)
            finally:dest.close()
        temporaire=racine/f'.restauration_{secrets.token_hex(6)}.db'
        try:
            temporaire.write_bytes(contenu)
            c=sqlite3.connect(temporaire)
            try:
                c.execute('DELETE FROM sessions')
                c.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',(m.maintenant(),u['login'],'Restauration de sauvegarde','Sessions invalidées après restauration'))
                c.commit()
            finally:c.close()
            os.replace(temporaire,m.BASE)
        finally:
            if temporaire.exists():temporaire.unlink()
    comptes.SESSION.set(None)
    return avant
