# Application web – Diagnostic des maladies des plantes (projet C3, PlantVillage, 38 classes)
# Modèle CNN entraîné en PyTorch puis exporté en ONNX ; exécution avec onnxruntime seulement.
# Lancement local : python app.py puis ouvrir http://127.0.0.1:7860
import json
import time
from pathlib import Path

import gradio as gr
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

ICI = Path(__file__).parent
META = json.loads((ICI / "classes.json").read_text(encoding="utf-8"))
CLASSES = META["classes"]                       # même ordre que pendant l'entraînement
TAILLE = META["taille"]                         # 224
MOYENNE = np.array(META["moyenne"], dtype=np.float32)   # normalisation ImageNet (identique à src/config.py)
ECART = np.array(META["ecart"], dtype=np.float32)
SEUIL = META["seuil_confiance"]                 # en dessous : « image non reconnue »

session = ort.InferenceSession(str(ICI / "modele.onnx"), providers=["CPUExecutionProvider"])


def pretraiter(image: Image.Image) -> np.ndarray:
    """Image PIL -> tableau (1, 3, 224, 224) normalisé, exactement comme à l'évaluation."""
    image = ImageOps.exif_transpose(image)      # photos de téléphone : respecter l'orientation
    image = image.convert("RGB").resize((TAILLE, TAILLE), Image.BILINEAR)
    x = (np.asarray(image, dtype=np.float32) / 255.0 - MOYENNE) / ECART
    return x.transpose(2, 0, 1)[None, ...]


def libelle(c: dict) -> str:
    return f"{c['culture']} – {c['maladie']}"


def diagnostiquer(image: Image.Image):
    if image is None:
        return {}, "Déposez ou photographiez une feuille."
    t0 = time.perf_counter()
    logits = session.run(None, {"image": pretraiter(image)})[0][0]
    probas = np.exp(logits - logits.max())
    probas /= probas.sum()
    duree = (time.perf_counter() - t0) * 1000
    k = int(probas.argmax())
    c, conf = CLASSES[k], float(probas[k])
    sortie = {libelle(CLASSES[i]): float(p) for i, p in enumerate(probas)}
    if conf < SEUIL:
        texte = (f"### ⚠️ Image non reconnue\n"
                 f"Confiance maximale : **{conf:.0%}** (seuil : {SEUIL:.0%}). "
                 "La photo ne ressemble pas assez aux images d'entraînement : photographiez **une seule "
                 "feuille**, de face, bien éclairée, sur un fond uni si possible.")
    else:
        etat = "saine ✅" if c["maladie"] == "Saine" else f"malade : **{c['maladie']}**"
        texte = (f"### Culture : {c['culture']}\n"
                 f"**Diagnostic probable** : feuille {etat}\n\n"
                 f"**Confiance** : {conf:.1%}")
    texte += (f"\n\n<small>Temps de calcul : {duree:.0f} ms (CPU). Outil pédagogique : il ne remplace "
              "pas l'avis d'un agronome ou d'un service de protection des végétaux.</small>")
    return sortie, texte


exemples = sorted(str(p) for p in (ICI / "exemples").glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})

demo = gr.Interface(
    fn=diagnostiquer,
    inputs=gr.Image(type="pil", label="Photo d'une feuille", sources=["upload", "webcam", "clipboard"]),
    outputs=[gr.Label(num_top_classes=3, label="3 diagnostics les plus probables"),
             gr.Markdown(label="Résultat")],
    examples=exemples or None,
    title="🌿 Diagnostic des maladies des plantes (CNN – PlantVillage)",
    description=("Photographiez ou déposez une feuille de l'une des 14 cultures suivantes : pommier, myrtillier, "
                 "cerisier, maïs, vigne, oranger, pêcher, poivron, pomme de terre, framboisier, soja, courge, "
                 "fraisier, tomate. Le réseau (entraîné sur PlantVillage, 38 classes, exporté en ONNX) "
                 "affiche la culture, la maladie probable et la confiance."),
    article=("**Limite connue** : le modèle a appris sur des feuilles photographiées en laboratoire, sur fond uni. "
             "Sur des photos prises au champ (fond de sol, plusieurs feuilles, ombres), il se trompe plus "
             "souvent : c'est pourquoi un message « image non reconnue » s'affiche quand la confiance est faible."),
    flagging_mode="never",
)

if __name__ == "__main__":
    demo.launch()
