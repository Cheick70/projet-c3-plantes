"""Export ONNX, vérification PyTorch = ONNX Runtime et préparation du dossier app/.

    python -m src.export_onnx --experience mobilenet_v3 --app

--app copie le modèle retenu dans app/modele.onnx et écrit app/classes.json.
"""
from __future__ import annotations

import argparse
import json
import shutil
import time

import numpy as np
import torch

from . import config
from .classes import CLASSES_FR
from .data import PlantVillage, preparer_splits, transformations
from .evaluate import charger, tableau_comparaison
from .utils import sauver_json


def exporter(nom_exp: str, vers_app: bool = False, n_verif: int = 256) -> dict:
    modele, ckpt = charger(nom_exp)
    classes = ckpt["classes"]
    chemin = config.MODELES / f"{nom_exp}.onnx"
    exemple = torch.randn(1, 3, config.TAILLE, config.TAILLE)
    kw = dict(input_names=["image"], output_names=["logits"], opset_version=17,
              dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}}, do_constant_folding=True)
    try:   # PyTorch >= 2.5 : on garde l'exportateur classique (TorchScript), comme au TP04
        torch.onnx.export(modele, exemple, str(chemin), dynamo=False, **kw)
    except TypeError:
        torch.onnx.export(modele, exemple, str(chemin), **kw)

    # --- Vérification sur de vraies images de test ---------------------------------------
    import onnx
    import onnxruntime as ort
    onnx.checker.check_model(onnx.load(str(chemin)))
    sess = ort.InferenceSession(str(chemin), providers=["CPUExecutionProvider"])
    _, _, test = preparer_splits()
    ds = PlantVillage(test.sample(n_verif, random_state=config.GRAINE), classes, transformations(False))
    x = torch.stack([ds[i][0] for i in range(len(ds))])
    with torch.no_grad():
        ref = modele(x).numpy()
    sortie = np.concatenate([sess.run(None, {"image": x[i:i + 32].numpy()})[0]
                             for i in range(0, len(x), 32)])
    ecart_max = float(np.abs(ref - sortie).max())
    accord = float((ref.argmax(1) == sortie.argmax(1)).mean())

    # --- Temps d'inférence ONNX Runtime, une image, CPU ----------------------------------
    x1 = x[:1].numpy()
    for _ in range(10):
        sess.run(None, {"image": x1})
    t = time.perf_counter()
    for _ in range(100):
        sess.run(None, {"image": x1})
    temps = (time.perf_counter() - t) / 100 * 1000

    res = {"experience": nom_exp, "fichier": chemin.name,
           "taille_onnx_mo": round(chemin.stat().st_size / 1e6, 2),
           "n_images_verif": len(ds), "ecart_max_logits": ecart_max,
           "accord_predictions": accord, "temps_onnx_ms": round(temps, 2),
           "opset": 17, "onnxruntime": ort.__version__}
    sauver_json(res, config.RESULTATS / f"onnx_{nom_exp}.json")
    print(f"[{nom_exp}] ONNX {res['taille_onnx_mo']} Mo – écart max {ecart_max:.2e} – "
          f"prédictions identiques : {accord:.1%} – {temps:.1f} ms/image (CPU)")

    if vers_app:
        shutil.copy(chemin, config.APP / "modele.onnx")
        meta = {"modele": nom_exp, "taille": config.TAILLE, "moyenne": list(config.MOYENNE),
                "ecart": list(config.ECART), "seuil_confiance": config.SEUIL_CONFIANCE,
                "classes": [{"id": c, "culture": CLASSES_FR[c][0], "maladie": CLASSES_FR[c][1]}
                            for c in classes]}
        (config.APP / "classes.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                                 encoding="utf-8")
        sauver_json({"experience_retenue": nom_exp}, config.RESULTATS / "modele_retenu.json")
        print(f"Modèle copié dans {config.APP / 'modele.onnx'}")
    tableau_comparaison()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--experience", required=True)
    ap.add_argument("--app", action="store_true", help="copier le modèle dans app/")
    a = ap.parse_args()
    exporter(a.experience, a.app)


if __name__ == "__main__":
    main()
