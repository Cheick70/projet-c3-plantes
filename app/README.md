---
title: Diagnostic des maladies des plantes (CNN)
emoji: 🌿
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.32.0
python_version: "3.12"
app_file: app.py
pinned: false
license: cc-by-nc-sa-4.0
---

# Diagnostic des maladies des plantes – projet C3 (PlantVillage, 38 classes)

L'utilisateur photographie une feuille ; l'application affiche la **culture**, la **maladie probable**
et la **confiance**, avec un message « image non reconnue » quand la confiance est sous le seuil.

- `app.py` : application Gradio (onnxruntime seulement, pas de PyTorch sur le serveur)
- `modele.onnx` : modèle retenu, exporté par `python -m src.export_onnx --experience <exp> --app`
- `classes.json` : ordre des classes, traduction française, taille d'entrée, normalisation, seuil
- `exemples/` : images d'exemple cliquables

Lancement local : `pip install gradio onnxruntime numpy pillow` puis `python app.py`.

Code, rapport et expériences : voir le dépôt GitHub du projet.
