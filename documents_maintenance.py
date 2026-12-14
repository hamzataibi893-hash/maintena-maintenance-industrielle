from io import BytesIO
from datetime import datetime, timezone
from urllib.parse import urlparse, urlencode
from xml.sax.saxutils import escape
import qrcode
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
import metier as m
import comptes
import photos
import extensions


def qr_machine(machine_id,adresse):
    comptes.exiger()
    parsed=urlparse(adresse.strip())
    if parsed.scheme not in ['http','https'] or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError('Adresse HTTP ou HTTPS valide requise, sans identifiants.')
    lien=parsed._replace(query=urlencode({'machine':int(machine_id)}),fragment='').geturl()
    image=qrcode.make(lien)
    flux=BytesIO();image.save(flux,format='PNG')
    return lien,flux.getvalue()


def rapport_intervention(identifiant):
    comptes.exiger()
    with m.connecter() as con:
        ligne=con.execute('''SELECT i.*,m.code,m.nom,m.zone FROM interventions i
             JOIN machines m ON m.id=i.machine_id WHERE i.id=?''',(identifiant,)).fetchone()
    if not ligne:raise ValueError('Intervention introuvable.')
    i=dict(ligne);elements=[];styles=getSampleStyleSheet()
    def texte(value,style='BodyText'):
        elements.extend([Paragraph(escape(str(value)).replace('\n','<br/>'),styles[style]),Spacer(1,8)])
    def tableau(rows,widths):
        t=Table([[Paragraph(escape(str(c)).replace('\n','<br/>'),styles['BodyText']) for c in row] for row in rows],colWidths=widths,repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6f0fa')),('GRID',(0,0),(-1,-1),.3,colors.HexColor('#d3dfeb')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
        elements.extend([t,Spacer(1,14)])
    texte('MAINTENA', 'Title')
    texte(f"Rapport d’intervention n° {i['id']}",'Heading1')
    texte(f"Édité le {datetime.now(timezone.utc):%d/%m/%Y à %H:%M UTC}")
    tableau([['Équipement','Identification'],['Code machine',i['code']],['Désignation',i['nom']],['Zone',i['zone']],['Statut actuel',i['statut']],['Priorité',i['priorite']],['Déclarant',i['declarant']],['Technicien',i['technicien'] or 'Non affecté'],['Date de déclaration (UTC)',i['cree_le']],['Échéance',i.get('echeance') or 'Non définie'],['Travail déclaré',f"{i['duree_minutes']} minutes"]],[6*cm,11*cm])
    for titre,valeur in [('Problème signalé',i['titre']+'\n'+i['description']),('Diagnostic',i['diagnostic']),('Actions réalisées',i['actions']),('Validation',i['validation'])]:
        texte(titre,'Heading2');texte(valeur or 'Non renseigné à ce stade.')
    texte('Ce document décrit le statut enregistré à la date d’édition. Une demande ouverte ne démontre pas un arrêt de la machine ; la durée de travail déclarée n’est pas le temps d’arrêt.')
    elements.append(PageBreak());texte('Historique des actions','Heading1')
    tableau([['Date UTC','Auteur / action','Commentaire']]+[[r['date_utc'],r['auteur']+'\n'+r['action'],r['commentaire']] for r in m.journal(identifiant)],[4*cm,5*cm,8*cm])
    pieces=extensions.mouvements(identifiant)
    texte('Pièces consommées','Heading2')
    if pieces:tableau([['Référence','Quantité consommée','Auteur']]+[[r['reference'],-r['quantite'],r['auteur']] for r in pieces],[6*cm,4*cm,7*cm])
    else:texte('Aucune consommation enregistrée.')
    for photo in photos.lister(intervention_id=identifiant):
        elements.append(PageBreak())
        texte('Preuve photographique','Heading1')
        texte(photo['action'],'Heading2')
        texte(f"Auteur : {photo['auteur']} | Date UTC : {photo['date_utc']}")
        flux=BytesIO(photo['contenu'])
        with PILImage.open(flux) as im:w,h=im.size
        flux.seek(0);ratio=min(17*cm/w,18*cm/h)
        elements.append(Image(flux,width=w*ratio,height=h*ratio))
        texte(photo['nom'])
    def pied(canvas,doc):
        canvas.setFillColor(colors.HexColor('#617b92'));canvas.setFont('Helvetica',8)
        canvas.drawString(2*cm,1*cm,'Maintena | Maintenance industrielle')
        canvas.drawRightString(19*cm,1*cm,f'Page {doc.page}')
    flux=BytesIO()
    SimpleDocTemplate(flux,leftMargin=2*cm,rightMargin=2*cm,topMargin=1.7*cm,bottomMargin=1.7*cm).build(elements,onFirstPage=pied,onLaterPages=pied)
    return flux.getvalue()


def bouton_rapport(identifiant,cle):
    import streamlit as st
    if st.button('Générer le rapport PDF',key=f'{cle}_generer'):
        # Le téléchargement correspond exactement à l'instant de génération.
        st.session_state[f'{cle}_pdf']=(identifiant,rapport_intervention(identifiant))
    stocke=st.session_state.get(f'{cle}_pdf')
    if stocke and stocke[0]==identifiant:
        st.download_button('Télécharger le rapport PDF',stocke[1],f'intervention_{identifiant}.pdf','application/pdf',key=f'{cle}_pdf_telecharger')
        st.caption('Rapport figé à sa génération. Régénère-le après une modification de l’intervention.')
