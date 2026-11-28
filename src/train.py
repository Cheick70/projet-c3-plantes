"""Entraînement d'un modèle et journalisation de l'expérience.

Exemples :
    python -m src.train --modele cnn_simple
    python -m src.train --modele cnn_simple --sans-augmentation --nom cnn_sans_aug
    python -m src.train --modele resnet18
    python -m src.train --modele mobilenet_v3

Transfer learning en deux phases (TP04) : d'abord la tête seule (backbone gelé),
puis tout le réseau avec un taux d'apprentissage plus faible (fine-tuning).
Le meilleur modèle est choisi sur la précision de VALIDATION ; le jeu de test n'est jamais utilisé ici.
"""
from __future__ import annotations

import argparse
import time

import pandas as pd
import torch
import torch.nn as nn
from tqdm.auto import tqdm

from . import config
from .data import chargeurs
from .models import construire_modele, geler_backbone, nb_parametres
from .utils import appareil, fixer_graine, journaliser_experience, sauver_json, description_materiel


def une_epoque(modele, loader, critere, dev, optimiseur=None, scaler=None):
    """Une passe sur le loader. Entraîne si un optimiseur est fourni, sinon évalue."""
    entrainement = optimiseur is not None
    modele.train(entrainement)
    perte_tot, justes, n = 0.0, 0, 0
    with torch.set_grad_enabled(entrainement):
        for x, y in tqdm(loader, leave=False, desc="train" if entrainement else "val"):
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            with torch.autocast(device_type="cuda" if dev.type == "cuda" else "cpu",
                                dtype=torch.float16, enabled=dev.type == "cuda"):
                sortie = modele(x)
                perte = critere(sortie, y)
            if entrainement:
                optimiseur.zero_grad(set_to_none=True)
                scaler.scale(perte).backward()
                scaler.step(optimiseur)
                scaler.update()
            perte_tot += perte.item() * y.size(0)
            justes += (sortie.argmax(1) == y).sum().item()
            n += y.size(0)
    return perte_tot / n, justes / n


def entrainer(nom_modele: str, nom_exp: str | None = None, augmentation: bool = True,
              label_smoothing: float = 0.1, **surcharges) -> dict:
    fixer_graine()
    hp = {**config.HYPERPARAMS[nom_modele], **{k: v for k, v in surcharges.items() if v is not None}}
    nom_exp = nom_exp or nom_modele
    dev = appareil()
    dl_train, dl_val, _, classes = chargeurs(hp["batch_size"], augmentation)

    modele = construire_modele(nom_modele, len(classes)).to(dev)
    critere = nn.CrossEntropyLoss(label_smoothing=label_smoothing)
    try:
        scaler = torch.amp.GradScaler("cuda", enabled=dev.type == "cuda")
    except (AttributeError, TypeError):           # PyTorch < 2.3
        scaler = torch.cuda.amp.GradScaler(enabled=dev.type == "cuda")
    print(f"[{nom_exp}] {nb_parametres(modele):,} paramètres – appareil : {dev}")

    def nouvel_optimiseur(lr, nb_epoques):
        params = [p for p in modele.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(params, lr=lr, weight_decay=hp["weight_decay"])
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, nb_epoques))
        return opt, sched

    # Phase 1 (transfer learning) : backbone gelé
    est_transfert = nom_modele != "cnn_simple"
    e_geles = hp.get("epochs_geles", 0) if est_transfert else 0
    if e_geles:
        geler_backbone(modele, nom_modele, True)
        opt, sched = nouvel_optimiseur(hp["lr"], e_geles)
    else:
        opt, sched = nouvel_optimiseur(hp["lr"], hp["epochs"])

    historique, meilleure, attente = [], -1.0, 0
    chemin_poids = config.MODELES / f"{nom_exp}.pt"
    t0 = time.time()
    for ep in range(1, hp["epochs"] + 1):
        if est_transfert and ep == e_geles + 1:      # Phase 2 : fine-tuning complet
            geler_backbone(modele, nom_modele, False)
            opt, sched = nouvel_optimiseur(hp.get("lr_finetune", hp["lr"] / 10), hp["epochs"] - e_geles)
        te = time.time()
        p_tr, a_tr = une_epoque(modele, dl_train, critere, dev, opt, scaler)
        p_va, a_va = une_epoque(modele, dl_val, critere, dev)
        sched.step()
        phase = "gelé" if ep <= e_geles else ("fine-tuning" if est_transfert else "complet")
        historique.append({"epoque": ep, "phase": phase, "perte_train": p_tr, "acc_train": a_tr,
                           "perte_val": p_va, "acc_val": a_va, "lr": opt.param_groups[0]["lr"],
                           "duree_s": time.time() - te})
        print(f"[{nom_exp}] ép. {ep:02d} ({phase}) perte {p_tr:.4f}/{p_va:.4f} "
              f"acc {a_tr:.4f}/{a_va:.4f} ({time.time() - te:.0f} s)")
        if a_va > meilleure:
            meilleure, attente = a_va, 0
            torch.save({"modele": nom_modele, "etat": modele.state_dict(), "classes": classes,
                        "epoque": ep, "acc_val": a_va}, chemin_poids)
        else:
            attente += 1
            if attente >= hp["patience"] and ep > e_geles:
                print(f"[{nom_exp}] arrêt anticipé (pas d'amélioration depuis {attente} époques)")
                break

    duree = time.time() - t0
    pd.DataFrame(historique).to_csv(config.RESULTATS / f"historique_{nom_exp}.csv", index=False)
    meilleure_ep = max(historique, key=lambda h: h["acc_val"])
    resume = {
        "experience": nom_exp, "modele": nom_modele, "augmentation": augmentation,
        "label_smoothing": label_smoothing, "epoques_faites": len(historique),
        "meilleure_epoque": meilleure_ep["epoque"], "acc_val": round(meilleure, 4),
        "perte_val": round(meilleure_ep["perte_val"], 4),
        "acc_train": round(meilleure_ep["acc_train"], 4),
        "duree_min": round(duree / 60, 1), "parametres": nb_parametres(modele),
        **{k: hp[k] for k in ("lr", "batch_size", "weight_decay")},
        "epochs_geles": e_geles, "lr_finetune": hp.get("lr_finetune", ""),
    }
    journaliser_experience(resume)
    sauver_json(description_materiel(), config.RESULTATS / "materiel.json")
    print(f"[{nom_exp}] meilleure précision de validation : {meilleure:.4f} (ép. {resume['meilleure_epoque']})")
    return resume


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modele", required=True, choices=list(config.HYPERPARAMS))
    ap.add_argument("--nom", default=None, help="nom de l'expérience (défaut : nom du modèle)")
    ap.add_argument("--sans-augmentation", action="store_true")
    ap.add_argument("--label-smoothing", type=float, default=0.1)
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--lr", type=float)
    ap.add_argument("--batch-size", type=int)
    a = ap.parse_args()
    entrainer(a.modele, a.nom, not a.sans_augmentation, a.label_smoothing,
              epochs=a.epochs, lr=a.lr, batch_size=a.batch_size)


if __name__ == "__main__":
    main()
