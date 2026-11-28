"""Évaluation complète sur le jeu de TEST (une seule fois, à la fin) et figures du rapport.

    python -m src.evaluate --experience resnet18
    python -m src.evaluate --toutes          # évalue toutes les expériences entraînées
    python -m src.evaluate --courbes         # courbes d'apprentissage uniquement

Produit, pour chaque expérience :
  results/metriques_<exp>.json        précision, F1 macro/pondéré, temps d'inférence, taille
  results/rapport_classes_<exp>.csv   précision, rappel, F1 et effectif par classe
  results/predictions_<exp>.csv       prédiction et confiance pour chaque image de test
  results/confusions_<exp>.csv        couples de classes les plus confondus
  results/figures/matrice_confusion_<exp>.png, erreurs_<exp>.png, f1_classes_<exp>.png
et le tableau comparatif results/comparaison.csv.
"""
from __future__ import annotations

import argparse
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from . import config
from .classes import culture, nom_court
from .utils import appareil, fixer_graine, sauver_json, lire_json

# PyTorch et scikit-learn ne sont importés que dans les fonctions qui en ont besoin :
# courbes_apprentissage() et tableau_comparaison() fonctionnent sans eux.

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 200, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})


def charger(nom_exp: str, dev=None):
    import torch
    from .models import construire_modele
    ckpt = torch.load(config.MODELES / f"{nom_exp}.pt", map_location="cpu", weights_only=False)
    m = construire_modele(ckpt["modele"], len(ckpt["classes"]), pre_entraine=False)
    m.load_state_dict(ckpt["etat"])
    m.eval()
    if dev is not None:
        m.to(dev)
    return m, ckpt


def predire(modele, loader, dev):
    import torch
    probas, cibles = [], []
    with torch.no_grad():
        for x, y in loader:
            p = torch.softmax(modele(x.to(dev)).float(), 1).cpu()
            probas.append(p)
            cibles.append(y)
    return torch.cat(probas).numpy(), torch.cat(cibles).numpy()


def temps_inference_cpu(modele, n: int = 100, echauffement: int = 10) -> float:
    """Temps moyen (ms) pour UNE image 224x224 sur CPU (threads par défaut de PyTorch)."""
    import torch
    m = modele.to("cpu").eval()
    x = torch.randn(1, 3, config.TAILLE, config.TAILLE)
    with torch.no_grad():
        for _ in range(echauffement):
            m(x)
        t = time.perf_counter()
        for _ in range(n):
            m(x)
    return (time.perf_counter() - t) / n * 1000


# --------------------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------------------
def figure_matrice(cm, classes, nom_exp):
    cmn = cm / cm.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(12, 10.5))
    im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    noms = [nom_court(c) for c in classes]
    ax.set_xticks(range(len(classes)), noms, rotation=90, fontsize=6)
    ax.set_yticks(range(len(classes)), noms, fontsize=6)
    for i in range(len(classes)):
        for j in range(len(classes)):
            if cm[i, j] and (i != j or cmn[i, j] < 0.995):
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=5,
                        color="white" if cmn[i, j] > 0.5 else "black")
    # Séparation des cultures
    cults = [culture(c) for c in classes]
    for k in range(1, len(classes)):
        if cults[k] != cults[k - 1]:
            ax.axhline(k - 0.5, color="grey", lw=0.4)
            ax.axvline(k - 0.5, color="grey", lw=0.4)
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Classe réelle")
    fig.colorbar(im, ax=ax, fraction=0.03, label="Proportion de la classe réelle")
    fig.tight_layout()
    fig.savefig(config.FIGURES / f"matrice_confusion_{nom_exp}.png")
    plt.close(fig)


def figure_erreurs(df_pred, classes, nom_exp, n=16):
    err = df_pred[~df_pred["correct"]].sort_values("confiance", ascending=False).head(n)
    if err.empty:
        return
    racine = config.dossier_donnees()
    cols = 4
    lignes = int(np.ceil(len(err) / cols))
    fig, axes = plt.subplots(lignes, cols, figsize=(cols * 3, lignes * 3.3))
    for ax in np.atleast_1d(axes).ravel():
        ax.axis("off")
    for ax, (_, r) in zip(np.atleast_1d(axes).ravel(), err.iterrows()):
        ax.imshow(Image.open(racine / r["chemin"]).convert("RGB"))
        ax.set_title(f"Réel : {nom_court(r['classe'])}\nPrédit : {nom_court(r['prediction'])}"
                     f"\nconfiance {r['confiance']:.0%}", fontsize=7)
    fig.tight_layout()
    fig.savefig(config.FIGURES / f"erreurs_{nom_exp}.png")
    plt.close(fig)


def figure_f1(rapport_df, nom_exp):
    d = rapport_df.sort_values("f1-score")
    fig, ax = plt.subplots(figsize=(7, 8))
    ax.barh([nom_court(c) for c in d.index], d["f1-score"], color="#2a6f97")
    ax.set_xlim(max(0, d["f1-score"].min() - 0.05), 1.0)
    ax.set_xlabel("F1-score (jeu de test)")
    ax.tick_params(axis="y", labelsize=6)
    fig.tight_layout()
    fig.savefig(config.FIGURES / f"f1_classes_{nom_exp}.png")
    plt.close(fig)


def courbes_apprentissage():
    """Une figure par expérience + une figure comparative (précision de validation)."""
    hist = sorted(config.RESULTATS.glob("historique_*.csv"))
    if not hist:
        return
    fig_c, ax_c = plt.subplots(figsize=(6.5, 3.8))
    for h in hist:
        nom = h.stem.replace("historique_", "")
        d = pd.read_csv(h)
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
        a1.plot(d["epoque"], d["perte_train"], "o-", ms=3, label="entraînement")
        a1.plot(d["epoque"], d["perte_val"], "s-", ms=3, label="validation")
        a1.set(xlabel="Époque", ylabel="Perte (entropie croisée)", title="Perte")
        a2.plot(d["epoque"], d["acc_train"], "o-", ms=3, label="entraînement")
        a2.plot(d["epoque"], d["acc_val"], "s-", ms=3, label="validation")
        a2.set(xlabel="Époque", ylabel="Précision (accuracy)", title="Précision")
        if (d["phase"] == "gelé").any():
            fin = d.loc[d["phase"] == "gelé", "epoque"].max() + 0.5
            for a in (a1, a2):
                a.axvline(fin, ls="--", c="grey", lw=0.8)
                a.text(fin, a.get_ylim()[1], " fine-tuning", fontsize=7, va="top", color="grey")
        for a in (a1, a2):
            a.legend(frameon=False)
            a.grid(alpha=0.3)
        fig.suptitle(nom)
        fig.tight_layout()
        fig.savefig(config.FIGURES / f"courbes_{nom}.png")
        plt.close(fig)
        ax_c.plot(d["epoque"], d["acc_val"], "o-", ms=3, label=nom)
    ax_c.set(xlabel="Époque", ylabel="Précision de validation")
    ax_c.grid(alpha=0.3)
    ax_c.legend(frameon=False, fontsize=8)
    fig_c.tight_layout()
    fig_c.savefig(config.FIGURES / "courbes_comparaison_val.png")
    plt.close(fig_c)


# --------------------------------------------------------------------------------------
# Évaluation
# --------------------------------------------------------------------------------------
def confusions_intra_culture(cm, classes, top=15):
    lignes = []
    for i, ci in enumerate(classes):
        for j, cj in enumerate(classes):
            if i != j and cm[i, j] > 0:
                lignes.append({"classe_reelle": ci, "classe_predite": cj, "nombre": int(cm[i, j]),
                               "taux": cm[i, j] / cm[i].sum(),
                               "meme_culture": culture(ci) == culture(cj)})
    df = pd.DataFrame(lignes)
    if df.empty:
        return df
    return df.sort_values("nombre", ascending=False).head(top * 3)


def evaluer(nom_exp: str) -> dict:
    import torch
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
    from .data import PlantVillage, preparer_splits, transformations
    from .models import nb_parametres
    fixer_graine()
    dev = appareil()
    modele, ckpt = charger(nom_exp, dev)
    classes = ckpt["classes"]
    _, _, test = preparer_splits()
    ds = PlantVillage(test, classes, transformations(False))
    loader = torch.utils.data.DataLoader(ds, batch_size=128, shuffle=False,
                                         num_workers=config.NUM_WORKERS)
    probas, y = predire(modele, loader, dev)
    yp = probas.argmax(1)

    df_pred = test.copy()
    df_pred["prediction"] = [classes[k] for k in yp]
    df_pred["confiance"] = probas.max(1)
    df_pred["correct"] = yp == y
    df_pred.to_csv(config.RESULTATS / f"predictions_{nom_exp}.csv", index=False)

    rapport = classification_report(y, yp, labels=range(len(classes)), target_names=classes,
                                    output_dict=True, digits=4, zero_division=0)
    rapport_df = pd.DataFrame(rapport).T.iloc[:len(classes)]
    rapport_df.to_csv(config.RESULTATS / f"rapport_classes_{nom_exp}.csv")

    cm = confusion_matrix(y, yp, labels=range(len(classes)))
    np.save(config.RESULTATS / f"confusion_{nom_exp}.npy", cm)
    conf = confusions_intra_culture(cm, classes)
    conf.to_csv(config.RESULTATS / f"confusions_{nom_exp}.csv", index=False)

    figure_matrice(cm, classes, nom_exp)
    figure_erreurs(df_pred, classes, nom_exp)
    figure_f1(rapport_df, nom_exp)

    nb_err = int((~df_pred["correct"]).sum())
    err_meme = int(sum(cm[i, j] for i in range(len(classes)) for j in range(len(classes))
                       if i != j and culture(classes[i]) == culture(classes[j])))
    taille_mo = (config.MODELES / f"{nom_exp}.pt").stat().st_size / 1e6
    met = {
        "experience": nom_exp, "modele": ckpt["modele"], "jeu": "test", "n_test": int(len(y)),
        "accuracy": float(accuracy_score(y, yp)),
        "f1_macro": float(f1_score(y, yp, average="macro")),
        "f1_pondere": float(f1_score(y, yp, average="weighted")),
        "f1_min": float(rapport_df["f1-score"].min()),
        "classe_f1_min": str(rapport_df["f1-score"].idxmin()),
        "nb_erreurs": nb_err, "erreurs_meme_culture": err_meme,
        "acc_val": float(ckpt.get("acc_val", float("nan"))),
        "parametres": nb_parametres(modele),
        "taille_pt_mo": round(taille_mo, 2),
        "temps_cpu_ms": round(temps_inference_cpu(modele), 2),
        "confiance_moy_correct": float(df_pred.loc[df_pred["correct"], "confiance"].mean()),
        "confiance_moy_erreur": float(df_pred.loc[~df_pred["correct"], "confiance"].mean())
        if nb_err else None,
    }
    sauver_json(met, config.RESULTATS / f"metriques_{nom_exp}.json")
    print(f"[{nom_exp}] TEST accuracy={met['accuracy']:.4f}  F1 macro={met['f1_macro']:.4f}  "
          f"CPU={met['temps_cpu_ms']} ms/image  taille={met['taille_pt_mo']} Mo")
    return met


def tableau_comparaison():
    lignes = [lire_json(p) for p in sorted(config.RESULTATS.glob("metriques_*.json"))]
    for l in lignes:
        onnx = lire_json(config.RESULTATS / f"onnx_{l['experience']}.json", {}) or {}
        l["taille_onnx_mo"] = onnx.get("taille_onnx_mo")
        l["temps_onnx_ms"] = onnx.get("temps_onnx_ms")
    df = pd.DataFrame(lignes)
    if not df.empty:
        df.to_csv(config.RESULTATS / "comparaison.csv", index=False)
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--experience")
    ap.add_argument("--toutes", action="store_true")
    ap.add_argument("--courbes", action="store_true")
    a = ap.parse_args()
    courbes_apprentissage()
    if a.courbes:
        return
    exps = [p.stem for p in sorted(config.MODELES.glob("*.pt"))] if a.toutes else [a.experience]
    for e in exps:
        if e:
            evaluer(e)
    print(tableau_comparaison())


if __name__ == "__main__":
    main()
