# Démonstration Maintena

## Présenter le projet honnêtement

« Maintena est une application de gestion de maintenance industrielle que j’ai développée. Je vous présente aujourd’hui un parcours sur des données fictives : elles permettent de tester la traçabilité, les droits des utilisateurs et le suivi des interventions. »

Les codes machines et pièces commencent par `DEMO-`, les titres d’intervention par `[DÉMO]`, et les auteurs historiques portent la mention `DÉMO`. Ces enregistrements ne sont ni des interventions réellement réalisées ni des résultats de clients. Les photographies ne sont pas inventées pour simuler des preuves : en ajouter uniquement si leur origine est expliquée.

## Parcours de présentation — environ 5 minutes

1. **Tableau de bord.** Montrer la répartition des statuts et les retards. Expliquer que les chiffres proviennent des enregistrements de la démonstration, pas de performances mesurées dans une usine.
2. **Parc machines.** Ouvrir `DEMO-PRESSE-HYD`, ses informations techniques et la génération de QR code. Pour scanner depuis un téléphone, l’adresse de l’application doit être accessible sur cet appareil ; `localhost` ne fonctionne que sur le PC qui héberge l’application.
3. **Interventions.** Choisir `[DÉMO] Fuite d’huile au raccord du vérin`. La demande commence au statut Signalée. Affecter un compte actif. Ne pas attribuer une intervention à un nom fictif saisi librement.
4. **Travaux.** Passer à En cours. Dans Pièces de rechange, sélectionner le kit de joints DEMO et consommer une unité sur cette intervention, avec le motif « Démonstration de remplacement de joint ». Montrer la variation de stock et l’historique.
5. **Validation.** Renseigner un diagnostic fictif, les actions et une durée de démonstration. Le technicien soumet ; le responsable valide. Montrer le journal conservé et le rapport PDF.
6. **Préventif.** Montrer les plans en retard, les échéances du jour et les prochaines opérations. Enregistrer une réalisation si nécessaire ; expliquer le calcul de la prochaine échéance.

La présentation modifie réellement les enregistrements de démonstration. Préparer une sauvegarde avant de commencer et la conserver si l’on souhaite retrouver le scénario initial ensuite. Une restauration remplace toute la base : ne pas restaurer un ancien instantané après avoir ajouté des données importantes sans les sauvegarder.

## Autres vues utiles

- `DEMO-FOUR-01` : exemple de sondes remplacées et d’intervention À valider.
- `DEMO-ARMOIRE-01` : intervention clôturée et consommation de ventilateurs.
- `DEMO-COMP-AIR` : intervention En cours et retard correctif.
- Stock : flexible et filtre d’air au-dessous de leur seuil, ventilateurs en rupture.
- Préventif : plans en retard, opérations du jour, échéances proches et réalisations historiques.

## Comptes et RFID

L’import ne crée aucun compte ni mot de passe. Utiliser le responsable existant pour la démonstration. Pour présenter des rôles séparés, créer un vrai compte technicien de démonstration dans Comptes et rôles, avec un mot de passe personnel. Les anciennes affectations DEMO utilisent le premier compte actif technicien/responsable disponible pour permettre la manipulation des scénarios.

Les badges et PIN restent ceux que l’on associe volontairement. Une saisie manuelle démontre le parcours logiciel RFID, pas une validation du lecteur matériel.

## Texte possible pour LinkedIn

J’ai développé Maintena, une application de digitalisation de la maintenance industrielle avec Python, Streamlit et SQLite. Elle regroupe la gestion du parc machines, les interventions correctives, la maintenance préventive, les pièces de rechange, les photos par étape, les rapports PDF et la traçabilité des actions. Des comptes par rôle, des QR codes machines et une option de connexion RFID avec PIN complètent le parcours. La démonstration repose sur des données fictives ; l’intégration et la validation sur un site industriel réel constituent une prochaine étape.

## Limites à expliquer

- Pas de connexion à un ERP ni de collecte automatique de mesures machine.
- Pas de disponibilité, MTBF ou MTTR calculés : ces indicateurs nécessitent une définition et une collecte des arrêts.
- Les retards sont affichés dans l’application ; aucun courriel ou message externe n’est envoyé.
- Le QR code nécessite un accès réseau adapté, et la RFID matérielle doit être testée avec le lecteur retenu.
- Usage local : un déploiement client nécessite une validation fonctionnelle, une infrastructure, des sauvegardes organisées et une revue de sécurité.

## Import

`python preparer_demo.py` est un outil d’administration locale à utiliser volontairement sur le PC propriétaire. Il ajoute le jeu une seule fois, dans une transaction. Les enregistrements antérieurs sont conservés et aucun utilisateur n’est ajouté. Réexécuter le script ne recrée pas les données et ne réinitialise pas les démonstrations déjà réalisées.

## Libellés de présentation

Les codes et intitulés affichés ont été harmonisés sans préfixe DEMO. Ces données restent des exemples fictifs ; leur provenance demeure conservée dans les tables lots_demo et elements_demo. Les références du parcours sont maintenant PRESSE-HYD, FOUR-01, ARMOIRE-01 et COMP-AIR. Le titre du scénario de fuite est « Fuite d’huile au raccord du vérin ».
