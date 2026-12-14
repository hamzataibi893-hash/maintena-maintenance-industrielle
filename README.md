# Maintena — Maintenance industrielle

Application locale Python, Streamlit et SQLite.

## Installation depuis Git

Prérequis : Python 3.11 ou plus récent et Git.

Après avoir cloné le dépôt, ouvrir un terminal dans son dossier :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Au premier démarrage, créer un compte responsable personnel. La base `maintenance.db` est créée automatiquement. Le dépôt ne contient ni compte prêt à l'emploi, ni base utilisateur, ni sauvegarde, ni photo d'intervention.

Pour charger volontairement le jeu de données fictives, après création du compte responsable :

```powershell
.\.venv\Scripts\python.exe preparer_demo.py
```

L'image d'arrière-plan incluse dans `assets/` est un visuel industriel généré par IA. Elle ne représente pas une installation cliente.

## Présentation avec données de démonstration

Le jeu fictif importé comprend 12 machines, 23 demandes correctives réparties sur les cinq statuts, 12 références de pièces, 12 plans préventifs et 6 réalisations historiques. Les codes `DEMO-` et les titres `[DÉMO]` permettent de les distinguer des saisies antérieures, qui sont conservées. Aucun compte ni badge n'est ajouté par cet import.

Le parcours client et un texte possible pour LinkedIn se trouvent dans `GUIDE_PRESENTATION.md`. Les métriques du jeu fictif ne représentent pas des performances industrielles réelles. Le script `preparer_demo.py` est idempotent ; le relancer ne duplique pas le jeu et ne réinitialise pas les scénarios déjà modifiés. `verifier_demo.py` vérifie l'import sur une base temporaire.

## Démarrage

Double-cliquer sur `lancer.bat`, ou ouvrir PowerShell dans ce dossier :

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Premier parcours

1. Au premier lancement, créer le compte responsable (mot de passe personnel de 10 caractères minimum, aucun compte prédéfini).
2. Dans **Comptes et rôles**, créer les comptes opérateur et technicien.
3. Dans **Parc machines**, ajouter un équipement avec un code unique.
4. Dans **Déclarer une panne**, créer une demande. Le compte connecté identifie l'auteur.
5. Dans **Interventions**, le responsable affecte un compte technicien actif. Ce technicien, ou le responsable, démarre et réalise l'intervention.
6. Consommer les pièces dans **Pièces de rechange** pendant que l'intervention est en cours.
7. Renseigner diagnostic, actions et durée cumulée, puis soumettre à validation. Seul le responsable valide ou demande une reprise.
8. Retrouver le journal, les photos et le rapport PDF dans l'intervention ou l'historique.

## Conservation des données

Les données, comptes et photos sont stockés dans `maintenance.db`. Le responsable peut télécharger un instantané cohérent dans **Sauvegardes**. Les sessions ne sont pas incluses dans cet export. Conserver aussi le code et le dossier `assets` pour réinstaller l'application. Les horodatages sont en UTC ; les échéances utilisent Africa/Casablanca.

La restauration accepte une base de la même version et du même schéma. Elle vérifie l'intégrité et les liens, demande une confirmation explicite et le mot de passe actuel, conserve la base précédente dans `sauvegardes/`, puis déconnecte les sessions. Après restauration, utiliser les identifiants présents dans la sauvegarde. Les fichiers de sauvegarde contiennent des données sensibles ; les conserver dans un emplacement protégé.

## Périmètre de cette version

Fiches machines, demandes correctives, affectation, exécution, validation, reprise, historique et tableau de bord. Connexion par compte avec mots de passe salés et dérivés par PBKDF2-SHA256 (600 000 itérations), sessions de 8 heures et blocage de 5 minutes après 5 échecs. Les contrôles des rôles s'appliquent aux écritures métier. Les utilisateurs authentifiés peuvent consulter les données ; le technicien peut travailler sur les correctifs qui lui sont affectés. Le responsable peut gérer les comptes, les équipements, le stock, les affectations et les validations. Les anciens noms saisis avant l'ajout de la connexion sont conservés ; ils ne sont pas rétroactivement authentifiés.

Application locale sur un serveur Streamlit unique ; le verrou de restauration protège les accès de ce processus. Ne pas utiliser plusieurs serveurs sur le même fichier SQLite. Un déploiement public exige HTTPS, une exploitation et des contrôles de sécurité adaptés.

La maintenance préventive comprend les plans périodiques par machine, les échéances et retards, l'enregistrement des réalisations et l'export CSV. La prochaine échéance est calculée à partir de la date réelle de réalisation, sans compter les échéances manquées comme réalisées. Un plan ne peut être enregistré comme réalisé deux fois le même jour. Les dates de planning utilisent Africa/Casablanca. Les alertes sont affichées dans l'application ; aucun message externe n'est envoyé.

La déclaration, les étapes correctives et les réalisations préventives acceptent des photos par caméra ou import JPG/PNG (8 photos maximum, 10 Mo par fichier, 25 mégapixels maximum). Elles sont sauvegardées dans SQLite dans la même transaction que l'action, et consultables dans les galeries des historiques. Le navigateur doit autoriser l'accès à la caméra ; à distance, la capture nécessite un contexte sécurisé HTTPS. La base contient les photos originales : éviter d'y inclure des données personnelles inutiles.

## QR codes, rapports et échéances

Dans **Parc machines**, générer le QR code PNG d'une fiche. L'adresse doit être accessible depuis l'appareil qui scanne ; `localhost` ne désigne que ce même appareil. Le QR contient un lien avec l'identifiant machine, jamais un mot de passe ; la connexion reste nécessaire. Une fiche peut ainsi être ouverte sur un téléphone avec une adresse réseau ou HTTPS adaptée.

Les rapports PDF regroupent machine, demande, diagnostic, actions, validation, journal, pièces consommées et photos associées aux étapes. Ils correspondent à l'instant de génération et doivent être régénérés après une modification.

Les nouvelles demandes correctives ont une échéance proposée : urgente aujourd'hui, haute à J+1, normale à J+7, basse à J+30. Ce sont des valeurs de démonstration, modifiables par le responsable et historisées. Les anciennes demandes restent sans échéance jusqu'à sa définition. Les retards sont signalés sur le tableau de bord et dans la fiche ; aucun message externe n'est envoyé.

## Pièces de rechange

Le responsable crée les références et enregistre les entrées. Techniciens et responsables enregistrent les consommations sur les interventions en cours, avec un motif. Les écritures conservent quantité, auteur et intervention ; un stock négatif est refusé. Une alerte apparaît au seuil de réapprovisionnement ou en dessous. Les quantités sont entières (utiliser une unité de conditionnement adaptée).

Une intervention ouverte ne prouve pas l'indisponibilité d'une machine ; aucun indicateur de disponibilité ou de temps d'arrêt n'est calculé.

## Vérification

`python verifier_extension.py` vérifie les droits, les transitions, les photos, le stock, les échéances, les QR, les rapports et la restauration sur une base temporaire. La base utilisateur n'est pas modifiée. Un rapport de test est généré dans `verification/`.

## Connexion RFID

La page de connexion propose **Badge RFID + PIN** en plus de l'identifiant et du mot de passe. Ce mode est destiné à un lecteur USB configuré en clavier (HID) : cliquer dans le champ badge, passer le badge, saisir le PIN et cliquer sur **Se connecter**. La validation automatique par la touche Entrée est désactivée sur ce formulaire pour éviter une tentative avant saisie du PIN.

Le responsable associe un badge à un compte actif dans **Badges RFID**, choisit un PIN de 6 à 12 chiffres et confirme avec son propre mot de passe. Un seul badge est actif par compte ; le remplacement invalide le précédent. La révocation ou le remplacement déconnecte les sessions du compte. La désactivation d'un compte interdit aussi l'accès par badge. Les rôles restent ceux du compte connecté.

Le numéro du badge est normalisé (espaces, tirets et deux-points retirés), puis stocké sous forme d'empreinte SHA-256 ; seuls ses quatre derniers caractères sont affichés. Le PIN est salé et dérivé par PBKDF2-SHA256. L'identifiant d'un badge seul ne prouve pas l'identité : le PIN reste obligatoire. Le blocage de 5 minutes après 5 échecs est partagé entre connexion RFID et mot de passe. Les sauvegardes de cette version incluent les associations RFID, sans les sessions.

Cette intégration n'accède pas directement à un lecteur série, PC/SC ou à un module RFID relié à l'ESP32. Ces matériels demandent un adaptateur de communication spécifique. La saisie manuelle permet de vérifier le parcours sans lecteur, mais ne valide pas le matériel.

`python verifier_rfid.py` teste sur une base temporaire les associations, les PIN, les rôles, le blocage, le remplacement, la révocation et l'écran de connexion.
