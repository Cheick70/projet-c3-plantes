"""Test du modèle retenu sur des photos de feuilles prises au téléphone (point 5 du sujet).

1. Déposer une dizaine de photos dans photos_reelles/ (jpg/png).
2. Remplir photos_reelles/etiquettes.csv (colonnes : fichier,classe_reelle,conditions)
   avec le nom de dossier PlantVillage de la vraie classe (ex. Tomato___Late_blight) si on la
   connaît, ou « inconnue » ; « conditions » décrit la prise de vue (ex. « au champ, fond de sol »).
3. python -m src.photos_reelles --experience mobilenet_v3

Le prétraitement est celui de l'application (ONNX Runtime), donc exactement ce que verra l'utilisateur.
"""
from __future__ import annotations

import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

from . import config
from .classes import nom_court
from .utils import sauver_json

EXT = {".jpg", ".jpeg", ".png", ".webp"}


def pretraiter(image: Image.Image) -> np.ndarray:
    image = ImageOps.exif_transpose(image).convert("RGB").resize((config.TAILLE, config.TAILLE),
                                                                 Image.BILINEAR)
    x = (np.asarray(image, dtype=np.float32) / 255.0 - np.array(config.MOYENNE, np.float32)) \
        / np.array(config.ECART, np.float32)
    return x.transpose(2, 0, 1)[None]


def tester(nom_exp: str) -> pd.DataFrame:
    import onnxruntime as ort
    sess = ort.InferenceSession(str(config.MODELES / f"{nom_exp}.onnx"),
                                providers=["CPUExecutionProvider"])
    classes = (config.SPLITS / "classes.txt").read_text(encoding="utf-8").splitlines()
    fichiers = sorted(p for p in config.PHOTOS_REELLES.iterdir() if p.suffix.lower() in EXT)
    if not fichiers:
        raise FileNotFoundError("Aucune photo dans photos_reelles/ : voir l'en-tête de ce script.")
    etiq_path = config.PHOTOS_REELLES / "etiquettes.csv"
    etiq = pd.read_csv(etiq_path).set_index("fichier") if etiq_path.exists() else pd.DataFrame()

    lignes = []
    for f in fichiers:
        logits = sess.run(None, {"image": pretraiter(Image.open(f))})[0][0]
        p = np.exp(logits - logits.max())
        p /= p.sum()
        top = np.argsort(p)[::-1][:3]
        reel = etiq.loc[f.name, "classe_reelle"] if f.name in etiq.index else "inconnue"
        cond = etiq.loc[f.name, "conditions"] if (f.name in etiq.index and "conditions" in etiq) else ""
        lignes.append({"fichier": f.name, "classe_reelle": reel, "conditions": cond,
                       "prediction": classes[top[0]], "confiance": float(p[top[0]]),
                       "top3": " | ".join(f"{nom_court(classes[k])} {p[k]:.0%}" for k in top),
                       "correct": (reel == classes[top[0]]) if reel != "inconnue" else None,
                       "culture_correcte": (reel.split("___")[0] == classes[top[0]].split("___")[0])
                       if reel != "inconnue" else None,
                       "sous_seuil": bool(p[top[0]] < config.SEUIL_CONFIANCE)})
    df = pd.DataFrame(lignes)
    df.to_csv(config.RESULTATS / "photos_reelles.csv", index=False)

    cols = 5
    n_l = int(np.ceil(len(df) / cols))
    fig, axes = plt.subplots(n_l, cols, figsize=(cols * 3, n_l * 3.5))
    for ax in np.atleast_1d(axes).ravel():
        ax.axis("off")
    for ax, (f, r) in zip(np.atleast_1d(axes).ravel(), zip(fichiers, df.itertuples())):
        ax.imshow(ImageOps.exif_transpose(Image.open(f)).convert("RGB"))
        couleur = "green" if r.correct else ("red" if r.correct is False else "black")
        ax.set_title(f"Réel : {nom_court(r.classe_reelle) if r.classe_reelle != 'inconnue' else '?'}"
                     f"\nPrédit : {nom_court(r.prediction)}\n{r.confiance:.0%}",
                     fontsize=7, color=couleur)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "photos_reelles.png")
    plt.close(fig)

    connues = df[df["classe_reelle"] != "inconnue"]
    resume = {"experience": nom_exp, "n_photos": int(len(df)), "n_etiquetees": int(len(connues)),
              "accuracy": float(connues["correct"].mean()) if len(connues) else None,
              "accuracy_culture": float(connues["culture_correcte"].mean()) if len(connues) else None,
              "confiance_moyenne": float(df["confiance"].mean()),
              "n_sous_seuil": int(df["sous_seuil"].sum()), "seuil": config.SEUIL_CONFIANCE}
    sauver_json(resume, config.RESULTATS / "photos_reelles.json")
    print(df[["fichier", "classe_reelle", "prediction", "confiance"]])
    print(json.dumps(resume, indent=2, ensure_ascii=False))
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--experience", required=True)
    tester(ap.parse_args().experience)
