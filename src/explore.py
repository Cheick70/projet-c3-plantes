"""Exploration du jeu PlantVillage (version « color ») : effectifs, tailles, exemples, statistiques.

    python -m src.explore
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from . import config
from .classes import nom_court
from .data import preparer_splits
from .utils import sauver_json

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 200, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})


def explorer(n_stats: int = 2000) -> dict:
    train, val, test = preparer_splits()
    df = pd.concat([train.assign(jeu="train"), val.assign(jeu="val"), test.assign(jeu="test")])
    racine = config.dossier_donnees()

    # 1. Effectifs par classe (figure + tableau)
    eff = df.groupby("classe").size().sort_values()
    fig, ax = plt.subplots(figsize=(7.5, 8))
    couleurs = ["#c8553d" if "healthy" in c else "#2a6f97" for c in eff.index]
    ax.barh([nom_court(c) for c in eff.index], eff.values, color=couleurs)
    for i, v in enumerate(eff.values):
        ax.text(v + 40, i, f"{v}", va="center", fontsize=6)
    ax.set_xlabel("Nombre d'images")
    ax.tick_params(axis="y", labelsize=6)
    ax.set_title("Effectif des 38 classes (rouge : feuilles saines)", fontsize=9)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "effectifs_classes.png")
    plt.close(fig)

    par_jeu = df.pivot_table(index="classe", columns="jeu", values="chemin", aggfunc="count")
    par_jeu = par_jeu[["train", "val", "test"]]
    par_jeu["total"] = par_jeu.sum(1)
    par_jeu.to_csv(config.RESULTATS / "effectifs_par_jeu.csv")

    # 2. Effectifs par culture
    cult = df.groupby("culture").agg(images=("chemin", "count"), classes=("classe", "nunique"))
    cult.sort_values("images", ascending=False).to_csv(config.RESULTATS / "effectifs_cultures.csv")

    # 3. Une image par classe
    fig, axes = plt.subplots(5, 8, figsize=(16, 10.6))
    exemples = df.groupby("classe").first()
    for ax in axes.ravel():
        ax.axis("off")
    for ax, (c, r) in zip(axes.ravel(), exemples.iterrows()):
        ax.imshow(Image.open(racine / r["chemin"]).convert("RGB"))
        ax.set_title(nom_court(c), fontsize=7)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "exemples_classes.png", dpi=120)
    plt.close(fig)

    # 4. Tailles et statistiques des pixels (échantillon aléatoire fixe)
    ech = df.sample(min(n_stats, len(df)), random_state=config.GRAINE)
    tailles, s1, s2, npix = {}, np.zeros(3), np.zeros(3), 0
    for p in ech["chemin"]:
        im = Image.open(racine / p).convert("RGB")
        tailles[im.size] = tailles.get(im.size, 0) + 1
        a = np.asarray(im, dtype=np.float64) / 255.0
        s1 += a.sum((0, 1))
        s2 += (a ** 2).sum((0, 1))
        npix += a.shape[0] * a.shape[1]
    moy = s1 / npix
    ecart = np.sqrt(s2 / npix - moy ** 2)

    stats = {
        "n_images": int(len(df)), "n_classes": int(df["classe"].nunique()),
        "n_cultures": int(df["culture"].nunique()),
        "n_train": int(len(train)), "n_val": int(len(val)), "n_test": int(len(test)),
        "classe_max": eff.index[-1], "effectif_max": int(eff.iloc[-1]),
        "classe_min": eff.index[0], "effectif_min": int(eff.iloc[0]),
        "rapport_desequilibre": round(float(eff.iloc[-1] / eff.iloc[0]), 1),
        "n_saines": int(df["classe"].str.contains("healthy").sum()),
        "tailles_echantillon": {f"{w}x{h}": n for (w, h), n in tailles.items()},
        "moyenne_rgb": [round(float(v), 4) for v in moy],
        "ecart_type_rgb": [round(float(v), 4) for v in ecart],
        "n_echantillon_stats": int(len(ech)),
    }
    sauver_json(stats, config.RESULTATS / "exploration.json")
    print(stats)
    return stats


if __name__ == "__main__":
    explorer()
