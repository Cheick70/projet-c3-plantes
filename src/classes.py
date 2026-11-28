"""Noms des 38 classes PlantVillage et leur traduction française (culture, maladie).

Les noms de dossiers du jeu « color » ont la forme Culture___Maladie (trois « _ »).
"""

CLASSES_FR = {
    "Apple___Apple_scab": ("Pommier", "Tavelure"),
    "Apple___Black_rot": ("Pommier", "Pourriture noire"),
    "Apple___Cedar_apple_rust": ("Pommier", "Rouille grillagée (rouille du cèdre)"),
    "Apple___healthy": ("Pommier", "Saine"),
    "Blueberry___healthy": ("Myrtillier", "Saine"),
    "Cherry_(including_sour)___Powdery_mildew": ("Cerisier", "Oïdium"),
    "Cherry_(including_sour)___healthy": ("Cerisier", "Saine"),
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": ("Maïs", "Cercosporiose (tache grise)"),
    "Corn_(maize)___Common_rust_": ("Maïs", "Rouille commune"),
    "Corn_(maize)___Northern_Leaf_Blight": ("Maïs", "Helminthosporiose du Nord"),
    "Corn_(maize)___healthy": ("Maïs", "Saine"),
    "Grape___Black_rot": ("Vigne", "Black-rot"),
    "Grape___Esca_(Black_Measles)": ("Vigne", "Esca"),
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": ("Vigne", "Brûlure des feuilles (Isariopsis)"),
    "Grape___healthy": ("Vigne", "Saine"),
    "Orange___Haunglongbing_(Citrus_greening)": ("Oranger", "Huanglongbing (verdissement des agrumes)"),
    "Peach___Bacterial_spot": ("Pêcher", "Tache bactérienne"),
    "Peach___healthy": ("Pêcher", "Saine"),
    "Pepper,_bell___Bacterial_spot": ("Poivron", "Tache bactérienne"),
    "Pepper,_bell___healthy": ("Poivron", "Saine"),
    "Potato___Early_blight": ("Pomme de terre", "Alternariose"),
    "Potato___Late_blight": ("Pomme de terre", "Mildiou"),
    "Potato___healthy": ("Pomme de terre", "Saine"),
    "Raspberry___healthy": ("Framboisier", "Saine"),
    "Soybean___healthy": ("Soja", "Saine"),
    "Squash___Powdery_mildew": ("Courge", "Oïdium"),
    "Strawberry___Leaf_scorch": ("Fraisier", "Brûlure des feuilles"),
    "Strawberry___healthy": ("Fraisier", "Saine"),
    "Tomato___Bacterial_spot": ("Tomate", "Tache bactérienne"),
    "Tomato___Early_blight": ("Tomate", "Alternariose"),
    "Tomato___Late_blight": ("Tomate", "Mildiou"),
    "Tomato___Leaf_Mold": ("Tomate", "Cladosporiose"),
    "Tomato___Septoria_leaf_spot": ("Tomate", "Septoriose"),
    "Tomato___Spider_mites Two-spotted_spider_mite": ("Tomate", "Acariens (tétranyque tisserand)"),
    "Tomato___Target_Spot": ("Tomate", "Corynesporiose (tache cible)"),
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": ("Tomate", "Virus de l'enroulement jaune (TYLCV)"),
    "Tomato___Tomato_mosaic_virus": ("Tomate", "Virus de la mosaïque (ToMV)"),
    "Tomato___healthy": ("Tomate", "Saine"),
}


def culture(nom_classe: str) -> str:
    """Culture (nom anglais du dossier), ex. 'Tomato'."""
    return nom_classe.split("___")[0]


def maladie(nom_classe: str) -> str:
    """Maladie (nom anglais du dossier), ex. 'Late_blight'."""
    return nom_classe.split("___")[1] if "___" in nom_classe else nom_classe


def libelle_fr(nom_classe: str) -> str:
    c, m = CLASSES_FR.get(nom_classe, (culture(nom_classe), maladie(nom_classe)))
    return f"{c} – {m}"


def nom_court(nom_classe: str) -> str:
    """Nom compact pour les axes des figures, ex. 'Tomato/Late_blight'."""
    c = culture(nom_classe).replace("_(including_sour)", "").replace("_(maize)", "").replace(",_bell", "")
    m = maladie(nom_classe).replace("_", " ").strip()
    return f"{c}/{m}"[:32]
