# Données – PlantVillage (version « color »)

Les images ne sont **pas** dans le dépôt (54 000 fichiers, environ 1 Go). Trois façons de les obtenir :

## 1. Kaggle Notebooks (recommandé : GPU gratuit, aucun téléchargement)
Dans un notebook Kaggle : **Add Input** → rechercher `abdallahalidev/plantvillage-dataset`.
Le code trouve automatiquement le dossier `/kaggle/input/plantvillage-dataset/.../color`.

## 2. Téléchargement local
1. Créer un compte gratuit sur https://www.kaggle.com.
2. Télécharger https://www.kaggle.com/datasets/abdallahalidev/plantvillage-dataset (bouton *Download*),
   ou avec l'API : `kaggle datasets download -d abdallahalidev/plantvillage-dataset -p data --unzip`
3. Vérifier que l'on obtient : `data/plantvillage dataset/color/<38 dossiers de classes>/*.JPG`

## 3. Autre emplacement
Définir la variable d'environnement `PLANTVILLAGE_DIR` vers le dossier `color`
(ex. Windows : `set PLANTVILLAGE_DIR=D:\donnees\plantvillage dataset\color`).

## Contenu
- 38 sous-dossiers `Culture___Maladie` (ex. `Tomato___Late_blight`, `Apple___healthy`), images JPEG 256 × 256.
- Seule la version **color** est utilisée (pas `grayscale` ni `segmented`).

## Découpage
Le découpage stratifié 70 / 15 / 15 (graine 42) est figé dans `results/splits/{train,val,test}.csv`
(chemins relatifs au dossier `color`). Il est créé au premier lancement de `python -m src.data`
puis versionné : tout le monde réutilise exactement les mêmes images de test.

## Référence et licence
Hughes, D. P. et Salathé, M. (2015). *An open access repository of images on plant health to enable the
development of mobile disease diagnostics.* arXiv:1511.08060. Copie Kaggle utilisée : licence
**CC BY-NC-SA 4.0** (citer les auteurs, pas d'usage commercial, partage dans les mêmes conditions).
Dépôt officiel : https://github.com/spMohanty/PlantVillage-Dataset
