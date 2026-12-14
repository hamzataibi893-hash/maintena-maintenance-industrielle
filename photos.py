"""Photos enregistrées dans SQLite avec leur étape d'intervention."""
from io import BytesIO
import warnings
from PIL import Image, UnidentifiedImageError
import metier as m


def initialiser():
    with m.connecter() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS photos_maintenance (
            id INTEGER PRIMARY KEY, evenement_id INTEGER REFERENCES evenements(id),
            realisation_id INTEGER REFERENCES realisations_preventives(id),
            nom TEXT NOT NULL, mime TEXT NOT NULL, contenu BLOB NOT NULL,
            date_utc TEXT NOT NULL,
            CHECK((evenement_id IS NOT NULL) != (realisation_id IS NOT NULL))
        )''')


def saisie(cle):
    import streamlit as st
    camera=None
    with st.container(border=True):
        st.markdown('**Photos de cette étape**')
        etat_camera=f'{cle}_camera_ouverte'
        if st.button('Prendre une photo',key=f'{cle}_ouvrir_camera',type='primary'):
            st.session_state[etat_camera]=True
        if st.session_state.get(etat_camera,False):
            if st.button('Fermer la caméra',key=f'{cle}_fermer_camera'):
                st.session_state[etat_camera]=False
                st.session_state.pop(f'{cle}_camera',None)
                st.rerun()
            camera=st.camera_input('Caméra — prendre la photo',key=f'{cle}_camera')
        fichiers=st.file_uploader('Importer des photos JPG ou PNG',type=['jpg','jpeg','png'],accept_multiple_files=True,key=f'{cle}_fichiers')
        st.caption('Autorise la caméra dans le navigateur pour prendre une photo. Maximum : 8 photos, 10 Mo par photo. Tu peux aussi importer les photos de ton téléphone.')
    return list(fichiers or [])+([camera] if camera else [])


def preparer(fichiers):
    if len(fichiers)>8:
        raise ValueError('Maximum 8 photos par étape.')
    resultats=[]
    for f in fichiers:
        contenu=f.getvalue()
        if not contenu or len(contenu)>10*1024*1024:
            raise ValueError('Chaque photo doit être non vide et inférieure à 10 Mo.')
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error',Image.DecompressionBombWarning)
                with Image.open(BytesIO(contenu)) as im:
                    format_image=im.format
                    if format_image not in ['JPEG','PNG']:
                        raise ValueError('Seuls les fichiers JPEG et PNG sont acceptés.')
                    if im.width*im.height>25_000_000:
                        raise ValueError('La photo dépasse 25 mégapixels.')
                    im.verify()
        except (UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning) as e:
            raise ValueError('Photo illisible ou trop volumineuse.') from e
        resultats.append({'nom':str(f.name).replace('\\','/').split('/')[-1][:150], 'mime':'image/jpeg' if format_image=='JPEG' else 'image/png','contenu':contenu})
    return resultats


def enregistrer(con, images, evenement_id=None, realisation_id=None):
    for image in images or []:
        con.execute('''INSERT INTO photos_maintenance
            (evenement_id,realisation_id,nom,mime,contenu,date_utc) VALUES (?,?,?,?,?,?)''',
            (evenement_id,realisation_id,image['nom'],image['mime'],image['contenu'],m.maintenant()))


def lister(intervention_id=None, realisation_id=None):
    with m.connecter() as con:
        if intervention_id is not None:
            return [dict(r) for r in con.execute('''SELECT p.*,e.action,e.auteur FROM photos_maintenance p
                JOIN evenements e ON e.id=p.evenement_id WHERE e.intervention_id=? ORDER BY p.id''',(intervention_id,))]
        return [dict(r) for r in con.execute('''SELECT p.*,r.technicien AS auteur,'Réalisation préventive' AS action
            FROM photos_maintenance p JOIN realisations_preventives r ON r.id=p.realisation_id
            WHERE r.id=? ORDER BY p.id''',(realisation_id,))]


def galerie(intervention_id=None,realisation_id=None,cle='galerie'):
    import streamlit as st
    images=lister(intervention_id,realisation_id)
    st.subheader('Photos et preuves des opérations')
    if not images:
        st.info('Aucune photo enregistrée pour cette intervention.')
        return
    for image in images:
        with st.expander(f"{image['action']} · {image['auteur']} · {image['date_utc']}",expanded=True):
            st.image(image['contenu'],caption=image['nom'],width='stretch')
            st.download_button('Télécharger la photo',image['contenu'],image['nom'],image['mime'],key=f"{cle}_{image['id']}")
