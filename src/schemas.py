"""Schémas du rapport (ne dépendent d'aucun résultat) : architecture du CNN de référence,
chaîne de traitement du projet et architecture de l'application.

    python -m src.schemas
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from . import config

BLEU, VERT, ORANGE, GRIS = "#2a6f97", "#52796f", "#c8553d", "#6c757d"


def _boite(ax, x, y, w, h, texte, couleur, fs=8, txt="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=couleur, ec="none"))
    ax.text(x + w / 2, y + h / 2, texte, ha="center", va="center", fontsize=fs, color=txt)


def _fleche(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=GRIS, lw=1.1))


def schema_cnn():
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 3.4)
    ax.axis("off")
    etapes = [("Image\n3×224×224", GRIS, 1.6), ("Bloc 1\n2×[Conv3×3-BN-ReLU]\nMaxPool\n32×112×112", BLEU, 2.6),
              ("Bloc 2\n64×56×56", BLEU, 2.2), ("Bloc 3\n128×28×28", BLEU, 1.8),
              ("Bloc 4\n256×14×14", BLEU, 1.4), ("Pooling\nglobal moyen\n256", VERT, 1.2),
              ("Dropout 0,4\nLinéaire\n256→38", ORANGE, 1.2), ("Softmax\n38 classes", GRIS, 1.0)]
    x = 0.1
    for i, (t, c, h) in enumerate(etapes):
        w = 1.25
        _boite(ax, x, 1.7 - h / 2, w, h, t, c, fs=7.5)
        if i:
            _fleche(ax, x - 0.13, 1.7, x - 0.02, 1.7)
        x += w + 0.15
    ax.text(5.6, 0.12, "Chaque bloc : Conv 3×3 (padding 1) → BatchNorm → ReLU, deux fois, puis MaxPool 2×2 "
            "(la résolution est divisée par 2, le nombre de filtres doublé).", ha="center", fontsize=7.5,
            color=GRIS)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "schema_cnn_simple.png")
    plt.close(fig)


def schema_pipeline():
    fig, ax = plt.subplots(figsize=(11, 2.6))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 2.6)
    ax.axis("off")
    etapes = [("PlantVillage\n« color »\n54 305 images", GRIS), ("Découpage stratifié\n70/15/15\ngraine 42", BLEU),
              ("Prétraitement\n224×224, ImageNet\n+ augmentation", BLEU),
              ("Entraînement\nCNN de référence\nResNet18, MobileNetV3", VERT),
              ("Sélection sur\nla validation", VERT), ("Évaluation\nsur le test\n(une seule fois)", ORANGE),
              ("Export ONNX\n+ vérification", ORANGE), ("Application\nGradio sur\nHF Spaces", GRIS)]
    w, x = 1.2, 0.1
    for i, (t, c) in enumerate(etapes):
        _boite(ax, x, 0.7, w, 1.3, t, c, fs=7)
        if i:
            _fleche(ax, x - 0.15, 1.35, x - 0.02, 1.35)
        x += w + 0.16
    fig.tight_layout()
    fig.savefig(config.FIGURES / "schema_pipeline.png")
    plt.close(fig)


def schema_app():
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.2)
    ax.axis("off")
    _boite(ax, 0.1, 1.0, 1.9, 1.3, "Navigateur ou\ntéléphone\n(photo / caméra)", GRIS, fs=8)
    ax.add_patch(FancyBboxPatch((2.5, 0.25), 7.3, 2.75, boxstyle="round,pad=0.02", fc="#eef3f7", ec=BLEU))
    ax.text(2.65, 2.82, "Hugging Face Space (CPU basic, gratuit) – app.py", fontsize=8, color=BLEU, va="top")
    _boite(ax, 2.8, 1.0, 1.7, 1.3, "Gradio\ngr.Interface", BLEU, fs=8)
    _boite(ax, 4.9, 1.0, 1.7, 1.3, "pretraiter()\n224×224\nnormalisation", VERT, fs=8)
    _boite(ax, 7.0, 1.6, 2.6, 0.9, "ONNX Runtime\nmodele.onnx", ORANGE, fs=8)
    _boite(ax, 7.0, 0.45, 2.6, 0.9, "classes.json\nculture, maladie, seuil", GRIS, fs=8)
    _fleche(ax, 2.0, 1.75, 2.78, 1.75)
    _fleche(ax, 4.5, 1.65, 4.88, 1.65)
    _fleche(ax, 6.6, 1.8, 6.98, 2.0)
    _fleche(ax, 6.6, 1.4, 6.98, 0.95)
    ax.text(5.0, 0.05, "Sortie : culture, maladie probable, confiance (3 classes les plus probables), "
            "« image non reconnue » sous le seuil", ha="center", fontsize=7.5, color=GRIS)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "schema_application.png")
    plt.close(fig)


if __name__ == "__main__":
    schema_cnn()
    schema_pipeline()
    schema_app()
    print("Schémas écrits dans", config.FIGURES)
