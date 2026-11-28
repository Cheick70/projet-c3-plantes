# Guide pas à pas : de zéro au rendu (projet C3)

Durée totale estimée : une journée de travail effectif, dont 2 à 3 h de calcul sur Kaggle.
Rendu : rapport DOCX + PDF, lien GitHub, lien de l'application. Date limite : 5/12/2026.

## Étape 0 – Personnaliser (5 min)
Dans `src/config.py`, remplacer `NOM1`, `NOM2`, `PRENOM_NOM1`, `PRENOM_NOM2`, `FORMATION`,
`LIEN_GITHUB` et `LIEN_APP`. Dans `README.md`, remplacer les noms et `<utilisateur>`.
Dans la page de titre du rapport, l'établissement et l'enseignant sont aussi à remplacer
(`src/make_report.py`, fonction `page_de_titre`).

## Étape 1 – Mettre le dépôt sur GitHub (10 min)
```bash
cd projet-c3-plantes
git init && git add . && git commit -m "Structure du projet C3"
git branch -M main
git remote add origin https://github.com/<utilisateur>/projet-c3-plantes.git
git push -u origin main
```
(Créer d'abord le dépôt vide « projet-c3-plantes », Public, sans README, sur github.com.)

## Étape 2 – Tout exécuter sur Kaggle (2 à 3 h de calcul)
1. https://www.kaggle.com/code → *New Notebook* → *File > Import Notebook* → `notebooks/kaggle_tout_en_un.ipynb`.
2. *Add Input* → `abdallahalidev/plantvillage-dataset`.
3. *Settings* : **Accelerator = GPU**, **Internet = On** (vérification du téléphone requise par Kaggle).
4. Dans la 1re cellule, remplacer `<utilisateur>` par votre compte GitHub. *Run All*.
5. À la fin, onglet *Output* : télécharger `projet_c3_resultats.zip` (et `projet_c3_poids.zip` pour garder les poids).
6. Décompresser `projet_c3_resultats.zip` à la racine du dépôt local (remplacer les fichiers).

Vérifier : `results/comparaison.csv` existe, la précision de test du modèle retenu est ≥ 0,95,
`app/modele.onnx` et `app/classes.json` existent, les notebooks contiennent leurs sorties.

## Étape 3 – Photos prises au téléphone (30 min)
1. Photographier une dizaine de feuilles (tomate, pomme de terre, poivron, maïs, vigne, pommier…),
   dans des conditions variées (sur la plante, sur fond de sol, sur papier blanc).
2. Les copier dans `photos_reelles/`, remplir `photos_reelles/etiquettes.csv`.
3. `python -m src.photos_reelles --experience <modele_retenu>` (le nom est dans `results/modele_retenu.json`).
4. Copier une de ces photos dans `app/exemples/`.

## Étape 4 – Tester l'application en local (10 min)
```bash
cd app && pip install gradio onnxruntime numpy pillow && python app.py
```
Ouvrir http://127.0.0.1:7860, tester les exemples et une photo de téléphone.

## Étape 5 – Déployer sur Hugging Face Spaces (20 min)
1. https://huggingface.co/new-space : nom `diagnostic-plantes`, SDK **Gradio**, template Blank,
   matériel **CPU basic (FREE)**, Public → *Create Space*.
2. Onglet *Files* → *Contribute* → *Upload files* : déposer **le contenu du dossier `app/`**
   (`app.py`, `requirements.txt`, `README.md`, `modele.onnx`, `classes.json`, dossier `exemples/`).
   *Commit changes to main*.
3. Attendre « Running ». Tester dans l'onglet *App*, depuis un téléphone aussi.
4. Faire 2 captures d'écran (une image d'exemple, une photo de téléphone) et les enregistrer sous
   `results/figures/capture_app_1.png` et `results/figures/capture_app_2.png`.
5. Mesurer le temps de réponse :
   `pip install gradio_client && python -m src.mesurer_app --url https://<utilisateur>-diagnostic-plantes.hf.space`

## Étape 6 – Générer et finaliser le rapport (2 à 3 h)
1. `python -m src.make_report` → `rapport/ProjetC3_<Nom1>_<Nom2>_rapport.docx` et `.pdf`.
   (Sans LibreOffice : `--sans-pdf`, puis export PDF depuis Word.)
2. Ouvrir le DOCX dans Word : rechercher **« compléter »** (Ctrl + F). Chaque repère surligné en jaune doit
   être remplacé : les valeurs manquantes signalent un résultat absent ; les paragraphes « [À compléter] »
   demandent vos propres commentaires (courbes, compromis entre modèles, erreurs observées, répartition du travail).
3. Relire les paragraphes d'interprétation (sections 4.2, 5.2, 5.3, 5.5, 7.2) et les ajuster à **vos** chiffres.
4. Mettre à jour la table des matières (clic droit > *Mettre à jour les champs* > *Mettre à jour toute la table*).
5. *Fichier > Exporter > Créer un document PDF/XPS*. Vérifier le PDF : figures, table des matières, liens.

> ⚠️ Si vous regénérez le rapport après l'avoir modifié dans Word, vos modifications seront écrasées :
> générez-le une dernière fois avec tous les résultats, **puis** faites les retouches manuelles.

## Étape 7 – Finaliser GitHub
1. Compléter le tableau de résultats du `README.md` (valeurs de `results/comparaison.csv`).
2. `git add . && git commit -m "Résultats, application et rapport" && git push`
3. Si un fichier dépasse 50 Mo : `git lfs track "*.onnx"` ou joindre les poids à une *Release*.

## Check-list du sujet avant l'envoi
- [ ] Rapport `.docx` **et** `.pdf`, nommés `ProjetC3_<Nom1>_<Nom2>_rapport`, PDF relu, aucun « à compléter ».
- [ ] Liens GitHub et application dans le rapport ; testés depuis un autre ordinateur.
- [ ] Précision de test ≥ 95 % (ou écart expliqué) ; discussion de la généralisation aux photos réelles.
- [ ] README : version de Python, `requirements.txt`, téléchargement des données, relance.
- [ ] Notebooks exécutés (sorties visibles), aucun chemin propre à un ordinateur.
- [ ] Application testée avec des images qui ne viennent pas du jeu de données.
- [ ] Courriel à somdaaugustin21@gmail.com, copie à Abdoulaye.sere@gmail.com et belemabdoulrahim@gmail.com.
- [ ] Préparer la soutenance (15 min, démonstration en direct, les deux membres parlent).
