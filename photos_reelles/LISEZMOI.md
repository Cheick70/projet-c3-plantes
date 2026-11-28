# Photos réelles (point 5 du sujet)

Déposer ici une dizaine de photos de feuilles **prises au téléphone** (jpg/png), si possible de
cultures présentes dans PlantVillage (tomate, pomme de terre, maïs, pommier, vigne, poivron...).

Varier les conditions : feuille sur la plante (fond de végétation ou de sol), lumière naturelle,
ombre, feuille posée sur une feuille de papier blanc (fond uni, proche du laboratoire), etc.
Cela permet de discuter le **biais du fond uniforme**.

Remplir `etiquettes.csv` (remplacer les deux lignes d'exemple) :
- `fichier` : nom du fichier image ;
- `classe_reelle` : nom du dossier PlantVillage (ex. `Tomato___Late_blight`, `Potato___healthy`)
  si la maladie est connue, sinon `inconnue` ;
- `conditions` : description courte de la prise de vue.

Puis : `python -m src.photos_reelles --experience <modele_retenu>`.
