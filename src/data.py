"""Préparation des données : inventaire, découpage stratifié figé, Dataset et transformations.

Usage en ligne de commande (crée results/splits/{train,val,test}.csv) :
    python -m src.data
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.model_selection import train_test_split

from . import config
from .classes import culture, maladie

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


# --------------------------------------------------------------------------------------
# Inventaire et découpage
# --------------------------------------------------------------------------------------
def inventaire(dossier: Path | None = None) -> pd.DataFrame:
    """Liste toutes les images : chemin relatif au dossier « color », classe, culture, maladie."""
    dossier = Path(dossier or config.dossier_donnees())
    lignes = []
    for d in sorted(p for p in dossier.iterdir() if p.is_dir()):
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in EXTENSIONS:
                lignes.append({"chemin": f"{d.name}/{f.name}", "classe": d.name,
                               "culture": culture(d.name), "maladie": maladie(d.name)})
    df = pd.DataFrame(lignes)
    if df.empty:
        raise RuntimeError(f"Aucune image trouvée dans {dossier}")
    return df


def classes_ordonnees(df: pd.DataFrame) -> list[str]:
    """Ordre des classes = ordre alphabétique des dossiers (identique partout, y compris l'app)."""
    return sorted(df["classe"].unique())


def decouper(df: pd.DataFrame, graine: int = config.GRAINE):
    """Découpage stratifié 70 / 15 / 15, fait une seule fois avec une graine fixée."""
    train, reste = train_test_split(df, test_size=config.PART_VAL + config.PART_TEST,
                                    stratify=df["classe"], random_state=graine)
    part_test = config.PART_TEST / (config.PART_VAL + config.PART_TEST)
    val, test = train_test_split(reste, test_size=part_test, stratify=reste["classe"],
                                 random_state=graine)
    return (train.reset_index(drop=True), val.reset_index(drop=True), test.reset_index(drop=True))


def preparer_splits(forcer: bool = False):
    """Crée (ou relit) les CSV du découpage. Les CSV sont versionnés : tout le monde
    retrouve exactement le même découpage, même avec une autre version de scikit-learn."""
    chemins = {n: config.SPLITS / f"{n}.csv" for n in ("train", "val", "test")}
    if not forcer and all(p.exists() for p in chemins.values()):
        return tuple(pd.read_csv(chemins[n]) for n in ("train", "val", "test"))
    df = inventaire()
    splits = decouper(df)
    for nom, part in zip(("train", "val", "test"), splits):
        part.to_csv(chemins[nom], index=False)
    classes = classes_ordonnees(df)
    (config.SPLITS / "classes.txt").write_text("\n".join(classes), encoding="utf-8")
    return splits


def lire_classes() -> list[str]:
    chemin = config.SPLITS / "classes.txt"
    if not chemin.exists():
        preparer_splits()
    return chemin.read_text(encoding="utf-8").splitlines()


# --------------------------------------------------------------------------------------
# PyTorch : transformations et Dataset
# --------------------------------------------------------------------------------------
def transformations(entrainement: bool, augmentation: bool = True):
    """Transformations. L'augmentation imite les variations d'une prise de vue réelle
    (cadrage, orientation, éclairage) sans changer la nature de la maladie."""
    from torchvision import transforms as T
    normaliser = T.Normalize(config.MOYENNE, config.ECART)
    if entrainement and augmentation:
        return T.Compose([
            T.RandomResizedCrop(config.TAILLE, scale=(0.7, 1.0), ratio=(0.9, 1.1)),
            T.RandomHorizontalFlip(),
            T.RandomVerticalFlip(),
            T.RandomRotation(20),
            T.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.25, hue=0.03),
            T.ToTensor(),
            normaliser,
        ])
    # Évaluation : simple redimensionnement 256 -> 224 (identique à app/app.py)
    return T.Compose([T.Resize((config.TAILLE, config.TAILLE)), T.ToTensor(), normaliser])


class PlantVillage:
    """Dataset PyTorch construit à partir d'un CSV de découpage."""

    def __init__(self, df: pd.DataFrame, classes: list[str], transform, racine: Path | None = None):
        self.racine = Path(racine or config.dossier_donnees())
        self.chemins = df["chemin"].tolist()
        index = {c: i for i, c in enumerate(classes)}
        self.cibles = np.array([index[c] for c in df["classe"]], dtype=np.int64)
        self.transform = transform

    def __len__(self):
        return len(self.chemins)

    def __getitem__(self, i):
        image = Image.open(self.racine / self.chemins[i]).convert("RGB")
        return self.transform(image), int(self.cibles[i])


def chargeurs(batch_size: int, augmentation: bool = True, num_workers: int = config.NUM_WORKERS):
    """Renvoie (loader_train, loader_val, loader_test, classes)."""
    import torch
    from torch.utils.data import DataLoader
    train, val, test = preparer_splits()
    classes = lire_classes()
    g = torch.Generator().manual_seed(config.GRAINE)
    kw = dict(batch_size=batch_size, num_workers=num_workers, pin_memory=torch.cuda.is_available(),
              persistent_workers=num_workers > 0)
    dl_train = DataLoader(PlantVillage(train, classes, transformations(True, augmentation)),
                          shuffle=True, generator=g, drop_last=True, **kw)
    dl_val = DataLoader(PlantVillage(val, classes, transformations(False)), shuffle=False, **kw)
    dl_test = DataLoader(PlantVillage(test, classes, transformations(False)), shuffle=False, **kw)
    return dl_train, dl_val, dl_test, classes


if __name__ == "__main__":
    tr, va, te = preparer_splits(forcer=True)
    print(f"train={len(tr)}  val={len(va)}  test={len(te)}  classes={tr['classe'].nunique()}")
