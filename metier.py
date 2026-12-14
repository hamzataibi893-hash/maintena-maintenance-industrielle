"""Stockage et règles de transition de la maintenance industrielle."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).parent / 'maintenance.db'
DB_LOCK=threading.RLock()
ETATS = ['Signalée', 'Affectée', 'En cours', 'À valider', 'Clôturée']


def maintenant():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@contextmanager
def connecter():
    with DB_LOCK:
        con=sqlite3.connect(BASE,timeout=15)
        con.row_factory=sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        try:
            with con:
                yield con
        finally:
            con.close()


def initialiser():
    with connecter() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS machines (
            id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL,
            nom TEXT NOT NULL, zone TEXT NOT NULL,
            criticite TEXT NOT NULL, description TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS interventions (
            id INTEGER PRIMARY KEY, machine_id INTEGER NOT NULL REFERENCES machines(id),
            titre TEXT NOT NULL, description TEXT NOT NULL,
            priorite TEXT NOT NULL, declarant TEXT NOT NULL,
            technicien TEXT NOT NULL DEFAULT '',
            statut TEXT NOT NULL DEFAULT 'Signalée',
            cree_le TEXT NOT NULL, modifie_le TEXT NOT NULL,
            diagnostic TEXT NOT NULL DEFAULT '', actions TEXT NOT NULL DEFAULT '',
            duree_minutes INTEGER NOT NULL DEFAULT 0, validation TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS evenements (
            id INTEGER PRIMARY KEY, intervention_id INTEGER NOT NULL REFERENCES interventions(id),
            date_utc TEXT NOT NULL, auteur TEXT NOT NULL,
            action TEXT NOT NULL, commentaire TEXT NOT NULL
        );
        ''')


def ajouter_machine(code, nom, zone, criticite, description):
    import comptes
    comptes.exiger("Responsable")
    if not all(x.strip() for x in [code, nom, zone]):
        raise ValueError('Le code, le nom et la zone sont obligatoires.')
    with connecter() as con:
        con.execute('INSERT INTO machines(code,nom,zone,criticite,description) VALUES (?,?,?,?,?)',
                    (code.strip().upper(), nom.strip(), zone.strip(), criticite, description.strip()))


def declarer(machine_id, titre, description, priorite, auteur, images=None):
    import comptes, extensions
    auteur=comptes.acteur()
    if not all(x.strip() for x in [titre, description, auteur]):
        raise ValueError('Renseigne le titre, la description et le déclarant.')
    date = maintenant()
    with connecter() as con:
        identifiant = con.execute('''INSERT INTO interventions
            (machine_id,titre,description,priorite,declarant,cree_le,modifie_le,echeance)
            VALUES (?,?,?,?,?,?,?,?)''', (machine_id,titre.strip(),description.strip(),priorite,auteur.strip(),date,date,extensions.echeance_par_defaut(priorite))).lastrowid
        evenement=con.execute('INSERT INTO evenements(intervention_id,date_utc,auteur,action,commentaire) VALUES (?,?,?,?,?)',
                    (identifiant,date,auteur.strip(),'Signalée',description.strip())).lastrowid
        if images:
            import photos
            photos.enregistrer(con,images,evenement_id=evenement)
    return identifiant


def transition(identifiant, attendu, cible, auteur, commentaire='', technicien='', diagnostic='', actions='', duree=0, images=None):
    import comptes
    u=comptes.exiger('Technicien','Responsable')
    auteur=comptes.acteur()
    if attendu in ['Signalée','À valider']:
        comptes.exiger('Responsable')
    if cible=='Affectée':
        if technicien not in [t['login'] for t in comptes.techniciens()]:
            raise ValueError('Choisis un technicien actif.')
    autorisees = {'Signalée':['Affectée'], 'Affectée':['En cours'], 'En cours':['À valider'], 'À valider':['Clôturée','En cours']}
    if cible not in autorisees.get(attendu,[]):
        raise ValueError('Transition non autorisée.')
    if not auteur.strip():
        raise ValueError('Identifie la personne réalisant cette action.')
    if cible == 'Affectée' and not technicien.strip():
        raise ValueError('Indique le technicien affecté.')
    if cible == 'À valider' and (not diagnostic.strip() or not actions.strip() or duree <= 0):
        raise ValueError('Diagnostic, actions et durée positive sont obligatoires.')
    if attendu == 'À valider' and not commentaire.strip():
        raise ValueError('Renseigne le commentaire de validation ou de refus.')
    date=maintenant()
    with connecter() as con:
        ligne=con.execute('SELECT * FROM interventions WHERE id=?',(identifiant,)).fetchone()
        if ligne is None or ligne['statut'] != attendu:
            raise ValueError('Le statut a changé. Actualise la page.')
        if u['role']=='Technicien' and ligne['technicien']!=u['login']:
            raise ValueError('Cette intervention ne t’est pas affectée.')
        champs={'statut':cible,'modifie_le':date}
        if cible=='Affectée': champs['technicien']=technicien.strip()
        if cible=='À valider': champs.update(diagnostic=diagnostic.strip(),actions=actions.strip(),duree_minutes=int(duree))
        if cible=='Clôturée': champs['validation']=commentaire.strip()
        con.execute('UPDATE interventions SET '+','.join(f'{c}=?' for c in champs)+' WHERE id=?',(*champs.values(),identifiant))
        detail=commentaire.strip()
        if cible=='Affectée': detail=f'Technicien : {technicien.strip()}. '+detail
        if cible=='À valider': detail=f'Diagnostic : {diagnostic.strip()} | Actions : {actions.strip()} | Durée : {duree} min. '+detail
        evenement=con.execute('INSERT INTO evenements(intervention_id,date_utc,auteur,action,commentaire) VALUES (?,?,?,?,?)',
                    (identifiant,date,auteur.strip(),f'{attendu} → {cible}',detail)).lastrowid
        if images:
            import photos
            photos.enregistrer(con,images,evenement_id=evenement)


def donnees():
    with connecter() as con:
        machines=[dict(r) for r in con.execute('SELECT * FROM machines ORDER BY code')]
        interventions=[dict(r) for r in con.execute('''SELECT i.*,m.code,m.nom,m.zone FROM interventions i
            JOIN machines m ON m.id=i.machine_id ORDER BY i.id DESC''')]
    return machines, interventions


def journal(identifiant):
    with connecter() as con:
        return [dict(r) for r in con.execute('SELECT * FROM evenements WHERE intervention_id=? ORDER BY id',(identifiant,))]
