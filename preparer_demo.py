"""Import local explicite et idempotent de données fictives pour présentation.

Exécuter sur le PC propriétaire : python preparer_demo.py
Aucun compte ni mot de passe n'est créé. Les saisies existantes sont conservées.
"""
from datetime import datetime, timezone, timedelta
import metier as m
import preventif
import photos
import comptes
import extensions
import rfid

JEU='maintenance_industrielle_demo_v1'

MACHINES=[
 ('PRESSE-HYD','Presse hydraulique d’assemblage','Assemblage A','Élevée','Circuit hydraulique, vérin de pressage et groupe de commande.'),
 ('COMP-AIR','Compresseur à vis','Utilités','Élevée','Production d’air comprimé pour les postes pneumatiques.'),
 ('CONV-01','Convoyeur à bande','Ligne de production 1','Moyenne','Transport de pièces avec détection de présence et motoréducteur.'),
 ('POMPE-01','Pompe de circulation','Utilités','Élevée','Circulation du fluide de refroidissement de l’atelier.'),
 ('CNC-01','Tour à commande numérique','Usinage','Élevée','Usinage de pièces, arrosage et lubrification centralisée.'),
 ('GROUPE-FROID','Groupe de refroidissement','Utilités','Élevée','Refroidissement des équipements de production.'),
 ('VENT-01','Ventilateur d’extraction','Traitement de l’air','Moyenne','Extraction d’air avec transmission et paliers.'),
 ('ROBOT-01','Cellule robotisée d’assemblage','Assemblage B','Élevée','Manipulation de pièces et capteurs de position.'),
 ('FOUR-01','Four de traitement','Traitement thermique','Élevée','Régulation de température et surveillance des sondes.'),
 ('EMBAL-01','Machine de conditionnement','Conditionnement','Moyenne','Scellage et transfert pneumatique des produits.'),
 ('INJECT-01','Presse d’injection','Moulage','Élevée','Injection, circuit hydraulique et refroidissement moule.'),
 ('ARMOIRE-01','Armoire de commande','Ligne de production 1','Élevée','Distribution de commande et ventilation de l’armoire.'),
]

# machine, titre, priorité, statut, ancienneté, délai relatif, diagnostic, actions, minutes
INTERVENTIONS=[
 (0,'Fuite d’huile au raccord du vérin','Haute','Signalée',0,1,'','',''),
 (1,'Fuite d’air sur le réseau de sortie','Haute','En cours',2,-1,'Flexible poreux repéré.','Localisation de fuite et préparation du remplacement.',30),
 (2,'Déport latéral de la bande transporteuse','Normale','À valider',3,2,'Réglage du guidage non conforme.','Réglage du guidage, remplacement de courroie et essai de défilement.',40),
 (3,'Fuite au niveau de la garniture de pompe','Haute','Clôturée',14,-10,'Garniture usée.','Remplacement simulé de la garniture et contrôle d’étanchéité.',60),
 (4,'Débit de lubrification insuffisant','Haute','Affectée',1,0,'','',''),
 (5,'Température de sortie élevée','Urgente','Signalée',0,0,'','',''),
 (6,'Vibrations inhabituelles du ventilateur','Normale','En cours',4,2,'Jeu observé sur un palier.','Remplacement du roulement ; contrôles finaux en cours.',35),
 (7,'Perte intermittente du signal de présence','Haute','Clôturée',20,-16,'Capteur de proximité défaillant.','Remplacement du capteur et du contacteur, puis essais de présence.',45),
 (8,'Écart de température affichée','Haute','À valider',2,0,'Sonde de température dégradée.','Remplacement des deux sondes et comparaison de lecture.',50),
 (9,'Scellage irrégulier des emballages','Normale','Affectée',2,3,'','',''),
 (0,'Colmatage du filtre hydraulique','Normale','Clôturée',30,-26,'Élément filtrant chargé.','Remplacement du filtre et contrôle de l’indication.',75),
 (11,'Ventilateur d’armoire à l’arrêt','Haute','Signalée',1,1,'','',''),
 (1,'Perte de rendement du compresseur','Normale','Clôturée',35,-31,'Filtre d’admission chargé.','Remplacement du filtre et essai de fonctionnement.',55),
 (3,'Bruit et vibration sur la pompe','Haute','En cours',5,-2,'Usure de roulement suspectée.','Contrôle du palier et préparation d’intervention.',25),
 (2,'Détection de pièces intermittente','Normale','Clôturée',10,-6,'Capteur encrassé puis instable.','Remplacement du capteur et vérification de détection.',30),
 (4,'Fuite de liquide de coupe','Normale','À valider',3,3,'Joint du raccord détérioré.','Remplacement du joint et nettoyage de la zone.',35),
 (7,'Position de fin de course incohérente','Haute','Signalée',0,2,'','',''),
 (10,'Fuite sur le refroidissement du moule','Haute','Affectée',3,-1,'','',''),
 (5,'Échange thermique dégradé','Normale','Clôturée',25,-21,'Encrassement de l’élément de filtration.','Nettoyage du circuit accessible et contrôle des mesures.',80),
 (10,'Hausse de température d’huile','Haute','En cours',1,0,'Refroidissement insuffisant à examiner.','Relevés de température et inspection en cours.',20),
 (9,'Chute de pression pneumatique','Normale','Clôturée',18,-14,'Flexible endommagé.','Remplacement de huit sections de flexible et contrôle de pression.',40),
 (8,'Joint de porte détérioré','Normale','Signalée',2,4,'','',''),
 (11,'Ventilation insuffisante de l’armoire','Haute','Clôturée',9,-5,'Deux ventilateurs usés.','Remplacement des ventilateurs et contrôle de ventilation.',50),
]

# référence, désignation, unité, quantité reçue, seuil
PIECES=[
 ('KIT-JOINT','Kit de joints hydrauliques','kit',12,3),
 ('FLEX-AIR','Flexible pneumatique préassemblé','pièce',10,3),
 ('ROUL-6204','Roulement de palier de démonstration','pièce',8,2),
 ('FILT-AIR','Filtre d’admission compresseur','pièce',2,2),
 ('SONDE-TEMP','Sonde de température','pièce',6,2),
 ('CAP-PROX','Capteur de proximité','pièce',10,3),
 ('VENT-24','Ventilateur d’armoire 24 V','pièce',2,1),
 ('COURROIE','Courroie de transmission','pièce',5,1),
 ('FILT-HYD','Élément filtrant hydraulique','pièce',7,2),
 ('GARN-POMPE','Garniture d’étanchéité de pompe','kit',3,2),
 ('CONTACTEUR','Contacteur de commande','pièce',4,1),
 ('LUBRIFIANT','Lubrifiant de maintenance','bidon',8,2),
]

# intervention, pièce, quantité ; consommations purement fictives
CONSOMMATIONS=[(3,9,1),(7,5,1),(8,4,2),(10,8,2),(12,3,1),(14,5,1),(15,0,3),(20,1,8),(6,2,2),(10,11,1),(2,7,1),(7,10,1),(22,6,2)]


def importer_local():
    m.initialiser();preventif.initialiser();photos.initialiser();comptes.initialiser();extensions.initialiser();rfid.initialiser()
    jour=preventif.aujourd_hui()
    maintenant=datetime.now(timezone.utc)
    def date_utc(jours,heures=0):
        return (maintenant-timedelta(days=jours)+timedelta(hours=heures)).isoformat(timespec='seconds')
    with m.connecter() as con:
        con.execute('BEGIN IMMEDIATE')
        con.execute('''CREATE TABLE IF NOT EXISTS lots_demo (
          code TEXT PRIMARY KEY,date_import TEXT NOT NULL,description TEXT NOT NULL)''')
        con.execute('''CREATE TABLE IF NOT EXISTS elements_demo (
          lot TEXT NOT NULL REFERENCES lots_demo(code),entite TEXT NOT NULL,identifiant INTEGER NOT NULL,
          PRIMARY KEY(lot,entite,identifiant))''')
        if con.execute('SELECT 1 FROM lots_demo WHERE code=?',(JEU,)).fetchone():
            return {'deja_present':True}
        # Tous les codes sont réservés à la démo ; un conflit provoque un rollback.
        codes=['DEMO-'+r[0] for r in MACHINES]
        if any(con.execute('SELECT 1 FROM machines WHERE code=?',(c,)).fetchone() for c in codes):
            raise ValueError('Un code DEMO existe déjà sans lot associé. Aucun import réalisé.')
        con.execute('INSERT INTO lots_demo VALUES (?,?,?)',(JEU,m.maintenant(),'Données fictives pour présentation commerciale et pédagogique ; aucun résultat client réel.'))
        def lier(entite,identifiant):
            con.execute('INSERT INTO elements_demo VALUES (?,?,?)',(JEU,entite,identifiant))
            return identifiant
        comptes_actifs=con.execute("SELECT login FROM utilisateurs WHERE actif=1 AND role IN ('Technicien','Responsable') ORDER BY CASE WHEN role='Technicien' THEN 0 ELSE 1 END,id").fetchall()
        affectation=comptes_actifs[0]['login'] if comptes_actifs else 'Technicien démo à réaffecter'
        machines=[]
        for code,nom,zone,criticite,description in MACHINES:
            identifiant=con.execute('INSERT INTO machines(code,nom,zone,criticite,description) VALUES (?,?,?,?,?)',
                ('DEMO-'+code,nom+' — DÉMO',zone,criticite,'[DÉMONSTRATION FICTIVE] '+description)).lastrowid
            machines.append(lier('machines',identifiant))
        interventions=[]
        statuts=['Signalée','Affectée','En cours','À valider','Clôturée']
        for index,(machine,titre,priorite,statut,age,delai,diagnostic,actions,duree) in enumerate(INTERVENTIONS):
            technicien=affectation if statut!='Signalée' else ''
            fin=date_utc(max(0,age-1)) if statut!='Signalée' else date_utc(age)
            identifiant=con.execute('''INSERT INTO interventions
              (machine_id,titre,description,priorite,declarant,technicien,statut,cree_le,modifie_le,diagnostic,actions,duree_minutes,validation,echeance)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
              (machines[machine],'[DÉMO] '+titre,'Scénario fictif : '+titre+'. Symptômes à confirmer lors du diagnostic. Aucun équipement réel n’a été inspecté.',priorite,
               'Opérateur — DÉMO',technicien,statut,date_utc(age),fin,diagnostic,actions,int(duree or 0),
               'Contrôle fictif conforme ; remise en service simulée.' if statut=='Clôturée' else '',(jour+timedelta(days=delai)).isoformat())).lastrowid
            interventions.append(lier('interventions',identifiant))
            etapes=statuts[:statuts.index(statut)+1]
            for k,etape in enumerate(etapes):
                auteur='Opérateur — DÉMO' if k==0 else ('Responsable — DÉMO' if etape in ['Affectée','Clôturée'] else 'Technicien — DÉMO')
                commentaire={
                    'Signalée':'Signalement fictif importé pour démonstration.',
                    'Affectée':'Affectation de démonstration au compte : '+affectation,
                    'En cours':'Travaux simulés en cours.',
                    'À valider':f'Diagnostic : {diagnostic} | Actions : {actions} | Durée : {duree or 0} min.',
                    'Clôturée':'Validation fictive : contrôle conforme et remise en service simulée.'}[etape]
                evenement=con.execute('INSERT INTO evenements(intervention_id,date_utc,auteur,action,commentaire) VALUES (?,?,?,?,?)',
                    (identifiant,date_utc(age,k*.5),auteur,etape+' — DÉMO',commentaire)).lastrowid
                lier('evenements',evenement)
        pieces=[]
        for reference,designation,unite,reception,seuil in PIECES:
            if con.execute('SELECT 1 FROM pieces WHERE reference=?',('DEMO-'+reference,)).fetchone():
                raise ValueError('Une référence de pièce DEMO existe déjà. Aucun import réalisé.')
            identifiant=con.execute('INSERT INTO pieces(reference,designation,unite,stock,seuil) VALUES (?,?,?,?,?)',
                ('DEMO-'+reference,designation+' — DÉMO',unite,reception,seuil)).lastrowid
            pieces.append(lier('pieces',identifiant))
            mouvement=con.execute('INSERT INTO mouvements_stock(piece_id,intervention_id,quantite,date_utc,auteur,motif) VALUES (?,?,?,?,?,?)',
                (identifiant,None,reception,date_utc(60),'Magasinier — DÉMO','Réception fictive initiale pour démonstration')).lastrowid
            lier('mouvements_stock',mouvement)
        for i,piece,quantite in CONSOMMATIONS:
            con.execute('UPDATE pieces SET stock=stock-? WHERE id=?',(quantite,pieces[piece]))
            age=INTERVENTIONS[i][4]
            mouvement=con.execute('INSERT INTO mouvements_stock(piece_id,intervention_id,quantite,date_utc,auteur,motif) VALUES (?,?,?,?,?,?)',
                (pieces[piece],interventions[i],-quantite,date_utc(age,1.2),'Technicien — DÉMO','Consommation fictive rattachée au scénario de démonstration')).lastrowid
            lier('mouvements_stock',mouvement)
        operations=[
          'Contrôle visuel du circuit hydraulique','Inspection des raccords pneumatiques','Contrôle du guidage de bande',
          'Inspection de la pompe et de ses raccords','Contrôle de la lubrification centralisée','Inspection du refroidissement',
          'Contrôle visuel des paliers','Vérification des capteurs de présence','Contrôle visuel des sondes et câbles',
          'Inspection du poste de scellage','Contrôle du circuit de refroidissement moule','Inspection visuelle de la ventilation d’armoire']
        decalages=[-5,-2,0,0,2,3,5,7,12,16,22,30]
        for index,operation in enumerate(operations):
            periode=30 if index%3 else 14
            prochaine=jour+timedelta(days=decalages[index])
            identifiant=con.execute('''INSERT INTO plans_preventifs
                (machine_id,operation,consignes,responsable,periodicite_jours,prochaine_date,cree_le)
                VALUES (?,?,?,?,?,?,?)''',(machines[index],'[DÉMO] '+operation,
                'Consignes fictives de présentation. Les opérations réelles doivent suivre la documentation constructeur et les procédures du site.',
                'Responsable — DÉMO',periode,prochaine.isoformat(),date_utc(90))).lastrowid
            lier('plans_preventifs',identifiant)
            if index<6:
                realisation=prochaine-timedelta(days=periode)
                rid=con.execute('''INSERT INTO realisations_preventives
                    (plan_id,echeance_prevue,date_realisation,technicien,actions,duree_minutes,resultat,enregistre_le)
                    VALUES (?,?,?,?,?,?,?,?)''',(identifiant,realisation.isoformat(),realisation.isoformat(),'Technicien — DÉMO',
                    'Contrôle fictif enregistré pour illustrer la traçabilité.',20+index*5,'Anomalie constatée' if index==1 else 'Conforme',date_utc((jour-realisation).days,1))).lastrowid
                lier('realisations_preventives',rid)
        con.execute('INSERT INTO audit_application(date_utc,auteur,action,detail) VALUES (?,?,?,?)',
            (m.maintenant(),'Import local autorisé — DÉMO','Chargement du jeu de démonstration',JEU))
    return {'deja_present':False,'machines':12,'interventions':len(INTERVENTIONS),'pieces':12,'plans_preventifs':12,'realisations_preventives':6}


if __name__=='__main__':
    print(importer_local())
