"""Configuration centrale du projet C3 – Diagnostic des maladies des plantes (PlantVillage).

Tous les scripts et notebooks lisent leurs paramètres ici : un seul endroit à modifier.
Les chemins sont relatifs à la racine du dépôt (aucun chemin propre à un ordinateur).
"""
from pathlib import Path
import os

# --------------------------------------------------------------------------------------
# Équipe (utilisé par le générateur de rapport)
# --------------------------------------------------------------------------------------
NOM1 = "Nom1"
NOM2 = "Nom2"
PRENOM_NOM1 = "Prénom1 Nom1"
PRENOM_NOM2 = "Prénom2 Nom2"
FORMATION = "Master 2 – Module CNN"
ETABLISSEMENT = "[Établissement – Département]"
ENSEIGNANT = "[Nom de l'enseignant]"
LIEN_GITHUB = "https://github.com/<utilisateur>/projet-c3-plantes"
LIEN_APP = "https://huggingface.co/spaces/<utilisateur>/diagnostic-plantes"

# --------------------------------------------------------------------------------------
# Chemins
# --------------------------------------------------------------------------------------
RACINE = Path(__file__).resolve().parents[1]

# Dossier « color » de PlantVillage. Ordre de recherche :
#   1. variable d'environnement PLANTVILLAGE_DIR
#   2. Kaggle Notebooks : /kaggle/input/plantvillage-dataset/color
#   3. data/plantvillage dataset/color (téléchargement local, voir data/README.md)
_CANDIDATS = [
    os.environ.get("PLANTVILLAGE_DIR", ""),
    "/kaggle/input/plantvillage-dataset/color",
    "/kaggle/input/plantvillage-dataset/plantvillage dataset/color",
    str(RACINE / "data" / "plantvillage dataset" / "color"),
    str(RACINE / "data" / "color"),
]


def dossier_donnees() -> Path:
    """Renvoie le premier dossier « color » existant, sinon lève une erreur explicite."""
    for c in _CANDIDATS:
        if c and Path(c).is_dir():
            return Path(c)
    raise FileNotFoundError(
        "Dossier PlantVillage « color » introuvable. Voir data/README.md "
        "ou définir la variable d'environnement PLANTVILLAGE_DIR."
    )


RESULTATS = RACINE / "results"
FIGURES = RESULTATS / "figures"
MODELES = RACINE / "models"            # poids .pt (non versionnés, voir .gitignore)
SPLITS = RESULTATS / "splits"          # découpage train / val / test figé (CSV versionnés)
APP = RACINE / "app"
PHOTOS_REELLES = RACINE / "photos_reelles"  # ~10 photos de feuilles prises au téléphone
RAPPORT = RACINE / "rapport"

for d in (RESULTATS, FIGURES, MODELES, SPLITS):
    d.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------------------
# Données et prétraitement
# --------------------------------------------------------------------------------------
GRAINE = 42                     # graine aléatoire unique (découpage, initialisation)
PART_TRAIN, PART_VAL, PART_TEST = 0.70, 0.15, 0.15
TAILLE = 224                    # taille d'entrée des réseaux (images source : 256 x 256)
MOYENNE = (0.485, 0.456, 0.406)  # normalisation ImageNet (identique dans app/app.py)
ECART = (0.229, 0.224, 0.225)

# --------------------------------------------------------------------------------------
# Entraînement (valeurs par défaut, surchargeables en ligne de commande)
# --------------------------------------------------------------------------------------
HYPERPARAMS = {
    "cnn_simple": {"epochs": 25, "lr": 1e-3, "batch_size": 64, "weight_decay": 1e-4,
                   "epochs_geles": 0, "patience": 5},
    "resnet18": {"epochs": 10, "lr": 1e-3, "lr_finetune": 1e-4, "batch_size": 64,
                 "weight_decay": 1e-4, "epochs_geles": 2, "patience": 3},
    "mobilenet_v3": {"epochs": 10, "lr": 1e-3, "lr_finetune": 2e-4, "batch_size": 64,
                     "weight_decay": 1e-4, "epochs_geles": 2, "patience": 3},
}
NUM_WORKERS = 2 if os.name != "nt" else 0   # Windows : 0 évite les erreurs de multiprocessing

# Seuil de confiance en dessous duquel l'application répond « image non reconnue » (bonus)
SEUIL_CONFIANCE = 0.60
