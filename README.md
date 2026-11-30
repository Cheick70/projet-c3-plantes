# 🌿 Projet C3 – Diagnostic des maladies des plantes (CNN, PlantVillage)

Projet de fin de module *Projets CNN : classification d'images* – Master 2.
Équipe : **Gaihon Cheick Aboubacar BAMABARA** et **Issouf FORGO**.

Un agriculteur photographie une feuille ; le modèle indique la **culture**, la **maladie probable** et la
**confiance**. Jeu de données : **PlantVillage** (Hughes et Salathé, 2015), version « color », 38 classes
culture / maladie, 14 cultures, environ 54 000 images 256 × 256.

| Lien | Adresse |
|---|---|
| Application déployée (Hugging Face Spaces) | https://huggingface.co/spaces/Cheickis70/diagnostic-plantes |
| Rapport PDF | [rapport/ProjetC3_BAMABARA_FORGO_rapport.pdf](rapport/ProjetC3_BAMABARA_FORGO_rapport.pdf) |
| Rapport DOCX | [rapport/ProjetC3_BAMABARA_FORGO_rapport.docx](rapport/ProjetC3_BAMABARA_FORGO_rapport.docx) |

![Capture de l'application](results/figures/capture_app_1.png)

## Résultats principaux (jeu de test)

> Tableau à recopier depuis `results/comparaison.csv` après exécution du notebook 03.

| Modèle | Précision test | F1 macro | CPU ONNX (ms/image) | Taille ONNX (Mo) |
|---|---|---|---|---|
| E1 – CNN de référence, sans augmentation | | | | |
| E2 – CNN de référence, avec augmentation | | | | |
| E3 – ResNet18 pré-entraîné (transfer learning) | | | | |
| E4 – MobileNetV3-Large pré-entraîné (bonus) | | | | |

Objectif du sujet : précision de test ≥ 95 %. Photos prises au téléphone : voir `results/photos_reelles.csv`
et la section 5.4 du rapport (biais du fond uniforme de laboratoire).

## Démarche

1. **Exploration** : effectifs des 38 classes, déséquilibre, exemples, tailles, statistiques des pixels.
2. **Découpage stratifié 70 / 15 / 15** figé avec la graine 42 (`results/splits/*.csv`, versionnés).
3. **CNN de référence** (4 blocs Conv-BN-ReLU, pooling global, Dropout), sans puis avec augmentation.
4. **Transfer learning** : ResNet18 et MobileNetV3-Large pré-entraînés sur ImageNet (tête gelée 2 époques, puis fine-tuning).
5. **Évaluation sur le test** (une seule fois) : précision, F1 macro et par classe, matrice de confusion,
   confusions entre maladies d'une même culture, exemples d'erreurs, temps d'inférence CPU, taille du fichier.
6. **Export ONNX** vérifié (mêmes prédictions que PyTorch) et **application Gradio** avec message
   « image non reconnue » sous un seuil de confiance (bonus).

## Organisation du dépôt

```
projet-c3-plantes/
├── README.md              ce fichier
├── GUIDE_ETAPES.md        procédure complète, de l'entraînement au rendu
├── requirements.txt       bibliothèques et versions
├── .gitignore             données, poids .pt, caches exclus
├── notebooks/
│   ├── 01_exploration.ipynb         exploration, découpage, schémas
│   ├── 02_entrainement.ipynb        expériences E1 à E4, courbes
│   ├── 03_evaluation_export.ipynb   test, erreurs, ONNX, photos réelles, rapport
│   └── kaggle_tout_en_un.ipynb      exécute les 3 notebooks sur Kaggle (GPU gratuit)
├── src/
│   ├── config.py          paramètres uniques (chemins, graine, hyperparamètres, noms)
│   ├── classes.py         38 classes et traduction française
│   ├── data.py            inventaire, découpage stratifié, Dataset, augmentations
│   ├── models.py          CNN de référence, ResNet18, MobileNetV3
│   ├── train.py           entraînement (2 phases pour le transfer learning), journal des expériences
│   ├── evaluate.py        métriques de test, figures, tableau comparatif
│   ├── export_onnx.py     export ONNX + vérification + copie dans app/
│   ├── photos_reelles.py  test sur des photos prises au téléphone
│   ├── explore.py, schemas.py   figures d'exploration et schémas
│   ├── mesurer_app.py     temps de réponse de l'application en ligne
│   └── make_report.py     génération du rapport DOCX + PDF à partir de results/
├── app/                   application déployée : app.py, requirements.txt, modele.onnx, classes.json, exemples/
├── results/               métriques (JSON/CSV), figures, découpage figé
├── photos_reelles/        photos prises au téléphone + etiquettes.csv
├── rapport/               rapport .docx et .pdf
└── data/README.md         comment télécharger les données (non versionnées)
```

## Installation et exécution

Python 3.9 à 3.12.

```bash
git clone https://github.com/Cheick70/projet-c3-plantes.git
cd projet-c3-plantes
python -m venv .venv && source .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt                       # GPU : installer d'abord torch CUDA (pytorch.org)
# Données : voir data/README.md
```

**Option A – Kaggle (recommandée, GPU gratuit)** : importer `notebooks/kaggle_tout_en_un.ipynb`, ajouter le
jeu `abdallahalidev/plantvillage-dataset`, activer le GPU et Internet, *Run All* (≈ 2 à 3 h), puis
décompresser `projet_c3_resultats.zip` à la racine du dépôt.

**Option B – en local, ligne de commande** :

```bash
python -m src.data                       # découpage figé
python -m src.explore && python -m src.schemas
python -m src.train --modele cnn_simple --sans-augmentation --nom cnn_sans_aug
python -m src.train --modele cnn_simple --nom cnn_aug
python -m src.train --modele resnet18
python -m src.train --modele mobilenet_v3
python -m src.evaluate --toutes
python -m src.export_onnx --experience mobilenet_v3 --app   # modèle retenu
python -m src.photos_reelles --experience mobilenet_v3
python -m src.make_report                # rapport DOCX + PDF
```

**Application en local** :

```bash
cd app
pip install gradio onnxruntime numpy pillow
python app.py            # puis ouvrir http://127.0.0.1:7860
```

## Références

- Hughes, D. P. et Salathé, M. (2015). *An open access repository of images on plant health…* arXiv:1511.08060.
- Mohanty, S. P., Hughes, D. P. et Salathé, M. (2016). *Using deep learning for image-based plant disease detection.* Frontiers in Plant Science, 7, 1419.
- He, K. et al. (2016). *Deep residual learning for image recognition.* CVPR.
- Howard, A. et al. (2019). *Searching for MobileNetV3.* ICCV.
- Singh, D. et al. (2020). *PlantDoc: A dataset for visual plant disease detection.* CoDS-COMAD.
