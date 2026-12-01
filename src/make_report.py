"""Génère le rapport ProjetC3_<Nom1>_<Nom2>_rapport.docx (et .pdf) à partir des résultats.

    python -m src.make_report            # DOCX + PDF (PDF : LibreOffice nécessaire)
    python -m src.make_report --sans-pdf

Tous les chiffres sont lus dans results/ (produits par vos exécutions). Tant qu'un résultat
n'existe pas, un repère surligné en jaune « [à compléter] » est inséré à sa place : le rapport
final ne doit plus en contenir. Les paragraphes d'interprétation sont à relire et à adapter.
Le document utilise les styles Titre 1 / Titre 2 de Word et une table des matières automatique ;
les figures et tableaux sont numérotés (champs SEQ) et cités dans le texte.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import config
from .classes import CLASSES_FR, culture, nom_court
from .utils import lire_json

R = config.RESULTATS
F = config.FIGURES
BLEU = RGBColor(0x1F, 0x3A, 0x5F)
GRIS = RGBColor(0x55, 0x5F, 0x6B)
A_COMPLETER = "[à compléter]"


# ======================================================================================
# Lecture des résultats
# ======================================================================================
def _csv(nom, **kw):
    p = R / nom
    return pd.read_csv(p, **kw) if p.exists() else None


class Resultats:
    def __init__(self):
        self.expl = lire_json(R / "exploration.json", {}) or {}
        self.exps = _csv("experiences.csv")
        self.comp = _csv("comparaison.csv")
        self.mat = lire_json(R / "materiel.json", {}) or {}
        self.retenu = (lire_json(R / "modele_retenu.json", {}) or {}).get("experience_retenue")
        if not self.retenu and self.comp is not None and len(self.comp):
            self.retenu = self.comp.sort_values("f1_macro").iloc[-1]["experience"]
        r = self.retenu
        self.m = lire_json(R / f"metriques_{r}.json", {}) if r else {}
        self.onnx = lire_json(R / f"onnx_{r}.json", {}) if r else {}
        self.conf = _csv(f"confusions_{r}.csv") if r else None
        self.par_classe = _csv(f"rapport_classes_{r}.csv", index_col=0) if r else None
        self.eff = _csv("effectifs_par_jeu.csv", index_col=0)
        self.reel = lire_json(R / "photos_reelles.json", {}) or {}
        self.reel_df = _csv("photos_reelles.csv")
        self.app = lire_json(R / "temps_reponse_app.json", {}) or {}
        self.m = self.m or {}
        self.onnx = self.onnx or {}
        self.hist = {x: _csv(f"historique_{x}.csv") for x in ORDRE_EXP}
        self.pred = _csv(f"predictions_{r}.csv") if r else None
        self.seuils = {}
        self.malade_saine = None
        self.saine_malade = None
        if self.pred is not None:
            p = self.pred
            ok = p["correct"].astype(bool)
            for t in (0.5, config.SEUIL_CONFIANCE, 0.7):
                self.seuils[t] = (float((ok & (p["confiance"] < t)).sum() / max(1, ok.sum())),
                                  int((~ok & (p["confiance"] < t)).sum()), int((~ok).sum()))
            saine_r = p["classe"].str.contains("healthy")
            saine_p = p["prediction"].str.contains("healthy")
            self.malade_saine = p[~saine_r & saine_p][["classe", "prediction", "confiance"]]
            self.saine_malade = p[saine_r & ~saine_p][["classe", "prediction", "confiance"]]

    def metrique(self, exp, cle):
        if self.comp is None:
            return None
        d = self.comp[self.comp["experience"] == exp]
        return None if d.empty or pd.isna(d.iloc[0].get(cle)) else d.iloc[0][cle]


def pct(v, dec=2):
    return None if v is None else f"{100 * float(v):.{dec}f} %".replace(".", ",")


def nb(v, dec=0):
    if v is None:
        return None
    s = f"{float(v):,.{dec}f}".replace(",", "\u202f").replace(".", ",")
    return s


# ======================================================================================
# Aides de mise en page
# ======================================================================================
class Rapport:
    def __init__(self):
        self.doc = Document()
        self.n_fig = 0
        self.n_tab = 0
        self._styles()

    # -- styles -------------------------------------------------------------------------
    def _styles(self):
        d = self.doc
        sec = d.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.3)
        sec.top_margin = sec.bottom_margin = Cm(2.2)
        st = d.styles
        normal = st["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(11)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        pf = normal.paragraph_format
        pf.space_after = Pt(6)
        pf.line_spacing = 1.15
        for niveau, taille, avant in ((1, 16, 18), (2, 13, 12), (3, 11.5, 10)):
            h = st[f"Heading {niveau}"]
            h.font.name = "Calibri"
            h.font.size = Pt(taille)
            h.font.bold = True
            h.font.color.rgb = BLEU
            h.element.rPr.rFonts.set(qn("w:asciiTheme"), "") if False else None
            rf = h.element.rPr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts")
                h.element.rPr.append(rf)
            for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rf.set(qn(a), "Calibri")
            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if rf.get(qn(a)) is not None:
                    del rf.attrib[qn(a)]
            h.paragraph_format.space_before = Pt(avant)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
        cap = st["Caption"]
        cap.font.name = "Calibri"
        cap.font.size = Pt(9.5)
        cap.font.italic = False
        cap.font.bold = False
        cap.font.color.rgb = GRIS
        cap.paragraph_format.space_after = Pt(10)
        # Pied de page : numéro de page
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._champ(p, "PAGE", "1", taille=9)

    # -- champs Word ----------------------------------------------------------------------
    def _champ(self, paragraphe, code, resultat, taille=None, gras=False):
        def run_xml():
            r = paragraphe.add_run()
            if taille:
                r.font.size = Pt(taille)
            r.bold = gras
            return r
        r = run_xml()
        fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "begin"); r._r.append(fc)
        r = run_xml()
        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {code} "
        r._r.append(it)
        r = run_xml()
        fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "separate"); r._r.append(fc)
        r = run_xml(); r.text = resultat
        r = run_xml()
        fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "end"); r._r.append(fc)

    # -- texte ----------------------------------------------------------------------------
    def titre(self, texte, niveau=1, saut=False):
        if saut:
            self.saut_page()
        return self.doc.add_heading(texte, level=niveau)

    def p(self, *morceaux, align=WD_ALIGN_PARAGRAPH.JUSTIFY, style=None, gras=False, taille=None,
          italique=False, apres=None):
        """Paragraphe ; un morceau None devient « [à compléter] » surligné.
        Un morceau tuple ('g', texte) est en gras, ('i', texte) en italique."""
        par = self.doc.add_paragraph(style=style)
        par.alignment = align
        if apres is not None:
            par.paragraph_format.space_after = Pt(apres)
        for m in morceaux:
            fmt = ""
            if isinstance(m, tuple):
                fmt, m = m
            if m is None:
                r = par.add_run(A_COMPLETER)
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            else:
                r = par.add_run(str(m))
            r.bold = gras or "g" in fmt
            r.italic = italique or "i" in fmt
            if taille:
                r.font.size = Pt(taille)
        return par

    def puces(self, items, style="List Bullet"):
        for it in items:
            if isinstance(it, (list, tuple)) and not (len(it) == 2 and it[0] in ("g", "i")):
                self.p(*it, style=style, apres=2)
            else:
                self.p(it, style=style, apres=2)

    def saut_page(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def a_completer(self, texte):
        par = self.doc.add_paragraph()
        r = par.add_run(f"[À compléter] {texte}")
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        r.italic = True
        return par

    # -- figures et tableaux ----------------------------------------------------------------
    def ref_fig(self):
        return f"figure {self.n_fig + 1}"

    def ref_tab(self):
        return f"tableau {self.n_tab + 1}"

    def legende(self, genre, texte):
        par = self.doc.add_paragraph(style="Caption")
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if genre == "Figure":
            self.n_fig += 1
            n = self.n_fig
        else:
            self.n_tab += 1
            n = self.n_tab
        r = par.add_run(f"{genre} ")
        r.bold = True
        self._champ(par, f"SEQ {genre} \\* ARABIC", str(n), gras=True)
        r = par.add_run(" – ")
        r.bold = True
        par.add_run(texte)
        if genre == "Tableau":
            par.paragraph_format.keep_with_next = True
            par.paragraph_format.space_before = Pt(6)
            par.paragraph_format.space_after = Pt(3)
        return n

    def figure(self, nom_fichier, legende, largeur=15.5):
        chemin = F / nom_fichier
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        if chemin.exists():
            par.add_run().add_picture(str(chemin), width=Cm(largeur))
        else:
            r = par.add_run(f"[Figure à produire : results/figures/{nom_fichier}]")
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            r.italic = True
            par.paragraph_format.space_before = Pt(30)
            par.paragraph_format.space_after = Pt(30)
        self.legende("Figure", legende)

    def tableau(self, entetes, lignes, legende, largeurs=None, taille=9, align_num=True):
        self.legende("Tableau", legende)
        t = self.doc.add_table(rows=1, cols=len(entetes))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, e in enumerate(entetes):
            c = t.rows[0].cells[i]
            c.text = ""
            r = c.paragraphs[0].add_run(str(e))
            r.bold = True
            r.font.size = Pt(taille)
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            self._ombre(c, "1F3A5F")
        # répéter la ligne d'en-tête sur chaque page
        trPr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
        for k, ligne in enumerate(lignes):
            cells = t.add_row().cells
            for i, v in enumerate(ligne):
                cells[i].text = ""
                par = cells[i].paragraphs[0]
                if v is None:
                    r = par.add_run(A_COMPLETER)
                    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
                else:
                    r = par.add_run(str(v))
                r.font.size = Pt(taille)
                if align_num and i > 0:
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if k % 2 == 1:
                    self._ombre(cells[i], "EEF3F7")
        for row in t.rows:
            for c in row.cells:
                for par in c.paragraphs:
                    par.paragraph_format.space_after = Pt(1)
                    par.paragraph_format.space_before = Pt(1)
        if largeurs:
            t.autofit = False
            grille = t._tbl.tblGrid
            for i, gc in enumerate(grille.findall(qn("w:gridCol"))):
                gc.set(qn("w:w"), str(int(Cm(largeurs[i]).twips)))
            for row in t.rows:
                row.cells[0]._tc.getparent()  # noqa
                for i, w in enumerate(largeurs):
                    row.cells[i].width = Cm(w)
        for row in t.rows:          # une ligne ne se coupe pas entre deux pages
            trPr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    @staticmethod
    def _ombre(cellule, couleur):
        tcPr = cellule._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), couleur)
        tcPr.append(shd)

    def code(self, texte):
        for ligne in texte.strip("\n").splitlines():
            par = self.doc.add_paragraph()
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.line_spacing = 1.0
            r = par.add_run(ligne if ligne else " ")
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            r.font.size = Pt(8)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def table_des_matieres(self):
        par = self.doc.add_paragraph()
        self._champ(par, 'TOC \\o "1-2" \\h \\z \\u',
                    "Clic droit > Mettre à jour les champs pour afficher la table des matières.")

    def sauver(self, chemin):
        # Word met à jour les champs (table des matières, numéros) à l'ouverture
        settings = self.doc.settings.element
        uf = OxmlElement("w:updateFields"); uf.set(qn("w:val"), "true")
        settings.append(uf)
        self.doc.save(str(chemin))


# ======================================================================================
# Contenu du rapport
# ======================================================================================
NOMS_MODELES = {"cnn_simple": "CNN de référence (conçu par l'équipe)", "resnet18": "ResNet18 pré-entraîné",
                "mobilenet_v3": "MobileNetV3-Large pré-entraîné"}
NOMS_EXP = {"cnn_sans_aug": "E1 – CNN de référence, sans augmentation",
            "cnn_aug": "E2 – CNN de référence, avec augmentation",
            "resnet18": "E3 – ResNet18, transfer learning",
            "mobilenet_v3": "E4 – MobileNetV3-Large, transfer learning"}
ORDRE_EXP = ["cnn_sans_aug", "cnn_aug", "resnet18", "mobilenet_v3"]


def _reel(v):
    """Valeur de config encore à personnaliser (entre crochets ou contenant <...>) -> repère jaune."""
    return None if (v.startswith("[") or "<" in v or v in ("Nom1", "Nom2")) else v


def page_de_titre(rp: Rapport, res: Resultats):
    for _ in range(3):
        rp.p("")
    rp.p(_reel(config.ETABLISSEMENT), align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
    rp.p(config.FORMATION, align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
    rp.p("Projet de fin de module – Réseaux de neurones convolutifs", align=WD_ALIGN_PARAGRAPH.CENTER,
         taille=11, italique=True)
    for _ in range(3):
        rp.p("")
    par = rp.p("Diagnostic des maladies des plantes", align=WD_ALIGN_PARAGRAPH.CENTER, gras=True, taille=26)
    par.runs[0].font.color.rgb = BLEU
    rp.p("Classification d'images de feuilles par CNN et transfer learning sur PlantVillage",
         align=WD_ALIGN_PARAGRAPH.CENTER, taille=13)
    rp.p(("g", "Code du projet : C3"), align=WD_ALIGN_PARAGRAPH.CENTER, taille=13)
    for _ in range(3):
        rp.p("")
    rp.p(("g", "Réalisé par : "), f"{config.PRENOM_NOM1} et {config.PRENOM_NOM2}",
         align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
    rp.p(("g", "Encadrement : "), _reel(config.ENSEIGNANT), align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
    rp.p(("g", "Date : "), date.today().strftime("%d/%m/%Y"), align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
    for _ in range(2):
        rp.p("")
    rp.p(("g", "Dépôt GitHub : "), config.LIEN_GITHUB, align=WD_ALIGN_PARAGRAPH.CENTER, taille=10.5)
    rp.p(("g", "Application déployée : "), config.LIEN_APP, align=WD_ALIGN_PARAGRAPH.CENTER, taille=10.5)


def resume(rp: Rapport, res: Resultats):
    rp.titre("Résumé", saut=True)
    m = res.m
    nom_ret = NOMS_EXP.get(res.retenu, res.retenu) if res.retenu else None
    rp.p("Ce projet vise à diagnostiquer automatiquement une maladie à partir de la photo d'une feuille. "
         "Nous utilisons le jeu de données PlantVillage (version « color ») : ",
         nb(res.expl.get("n_images")), " images de feuilles saines ou malades, réparties en 38 classes "
         "culture / maladie couvrant 14 cultures. Après un découpage stratifié figé (70 / 15 / 15 %, graine 42), "
         "nous avons entraîné un CNN de référence conçu par l'équipe, puis deux réseaux pré-entraînés sur "
         "ImageNet, ResNet18 et MobileNetV3-Large, en transfer learning (tête seule puis fine-tuning). "
         "Le modèle retenu (", nom_ret, ") atteint une précision de ", pct(m.get("accuracy")),
         " et un F1 macro de ", pct(m.get("f1_macro")), " sur le jeu de test (",
         nb(m.get("n_test")), " images), pour ", nb(res.onnx.get("taille_onnx_mo"), 1),
         " Mo au format ONNX et ", nb(res.onnx.get("temps_onnx_ms"), 1),
         " ms par image sur CPU. Les erreurs restantes concernent surtout des maladies d'une même culture. "
         "Le test sur des photos prises au téléphone (précision : ", pct(res.reel.get("accuracy"), 0),
         ") montre la limite principale du jeu de données, photographié sur fond uniforme de laboratoire. "
         "Le modèle est exporté en ONNX et servi par une application Gradio hébergée gratuitement sur "
         "Hugging Face Spaces : ", config.LIEN_APP, ".")
    rp.p(("g", "Mots-clés : "), "réseau de neurones convolutif, transfer learning, ResNet18, MobileNetV3, "
         "PlantVillage, maladies des plantes, ONNX, Gradio.")
    rp.titre("Table des matières", saut=True)
    rp.table_des_matieres()


def introduction(rp: Rapport, res: Resultats):
    rp.titre("1. Introduction", saut=True)
    rp.titre("1.1 Contexte", 2)
    rp.p("Les maladies des cultures provoquent chaque année des pertes de rendement importantes, en particulier "
         "pour les petites exploitations qui n'ont pas facilement accès à un agronome. Le diagnostic visuel d'une "
         "feuille (taches, décolorations, moisissures) est souvent le premier indice. La diffusion des "
         "smartphones rend possible un outil de pré-diagnostic : l'agriculteur photographie une feuille et "
         "obtient en quelques secondes la maladie la plus probable (Hughes et Salathé, 2015 ; Mohanty et al., 2016).")
    rp.titre("1.2 Objectif et utilisateurs visés", 2)
    rp.p("L'objectif est de construire un classifieur d'images qui, à partir de la photo d'une feuille, "
         "renvoie la culture, la maladie probable (ou « saine ») et un niveau de confiance, puis de le mettre "
         "à disposition sous la forme d'une application web gratuite utilisable depuis un téléphone. "
         "Les utilisateurs visés sont des agriculteurs, techniciens agricoles et étudiants. L'outil est "
         "une aide au pré-diagnostic : il ne remplace pas l'expertise d'un agronome.")
    rp.titre("1.3 Erreur la plus grave et métriques", 2)
    rp.p("Deux erreurs n'ont pas le même coût. Prédire « saine » pour une feuille malade est la plus grave : "
         "aucun traitement n'est engagé et la maladie se propage. Confondre deux maladies d'une même culture "
         "(par exemple alternariose et mildiou de la tomate) conduit à un traitement inadapté. Confondre deux "
         "cultures est moins probable et facilement repérable par l'utilisateur.")
    rp.p("La ", ("g", "métrique principale"), " est la précision globale (accuracy) sur le jeu de test, imposée "
         "par le sujet avec un minimum de 95 %. Comme les 38 classes sont déséquilibrées, la précision globale "
         "peut masquer une classe rare mal reconnue : nous suivons donc aussi le ", ("g", "F1-score macro"),
         " (moyenne non pondérée des F1 par classe) et le F1 de la classe la plus faible. Pour le déploiement, "
         "nous comparons enfin le temps d'inférence sur CPU et la taille du fichier du modèle.")
    rp.titre("1.4 Organisation du rapport", 2)
    rp.p("La section 2 décrit les données et leur préparation, la section 3 les architectures et le protocole "
         "d'entraînement, la section 4 les expériences et les résultats sur le jeu de test, la section 5 "
         "l'analyse des erreurs et la généralisation à des photos réelles, la section 6 le déploiement, et la "
         "section 7 conclut.")


def donnees(rp: Rapport, res: Resultats):
    e = res.expl
    rp.titre("2. Données", saut=True)
    rp.titre("2.1 Source et licence", 2)
    rp.p("Nous utilisons PlantVillage (Hughes et Salathé, 2015), dans la copie Kaggle « plantvillage-dataset » "
         "(abdallahalidev), version ", ("g", "color"), " (images RGB d'origine ; les versions « grayscale » et "
         "« segmented » ne sont pas utilisées). Les images ont été prises en conditions contrôlées : une feuille "
         "détachée, posée sur un fond uniforme, éclairage homogène. La copie Kaggle utilisée est publiée sous "
         "licence CC BY-NC-SA 4.0 (attribution, pas d'usage commercial, partage dans les mêmes conditions) : "
         "l'usage pédagogique de ce projet est autorisé, à condition de citer les auteurs, de ne pas en faire "
         "un usage commercial et de diffuser les éventuelles adaptations sous la même licence.")
    rp.titre("2.2 Taille et classes", 2)
    rp.p("Le jeu contient ", nb(e.get("n_images")), " images de 256 × 256 pixels (taille vérifiée sur un "
         "échantillon de ", nb(e.get("n_echantillon_stats")), " images : ",
         ", ".join(f"{k} ({v})" for k, v in e.get("tailles_echantillon", {}).items()) or None,
         "), réparties en ", nb(e.get("n_classes")), " classes culture / maladie sur ", nb(e.get("n_cultures")),
         " cultures. Les 38 classes et leur traduction sont données au ", rp.ref_tab(),
         " ; un exemple par classe est montré à la ", f"figure {rp.n_fig + 1}", ".")
    lignes = []
    for c, (cu, ma) in CLASSES_FR.items():
        n = int(res.eff.loc[c, "total"]) if res.eff is not None and c in res.eff.index else None
        lignes.append([c.replace("___", " / "), f"{cu} – {ma}", nb(n)])
    rp.tableau(["Classe (dossier PlantVillage)", "Culture – maladie (français)", "Images"], lignes,
               "Les 38 classes de PlantVillage et leur effectif total", largeurs=[7.2, 6.8, 2.0], taille=8)
    rp.figure("exemples_classes.png", "Un exemple d'image par classe (jeu PlantVillage « color »). Toutes les "
              "feuilles sont photographiées sur un fond uniforme de laboratoire.", 16)
    rp.titre("2.3 Déséquilibre des classes", 2)
    rp.p(f"La {rp.ref_fig()} montre l'effectif de chaque classe. La plus grande, ", e.get("classe_max"), " (",
         nb(e.get("effectif_max")), " images), est ", nb(e.get("rapport_desequilibre"), 1),
         " fois plus grande que la plus petite, ", e.get("classe_min"), " (", nb(e.get("effectif_min")),
         " images). Les feuilles saines représentent ", nb(e.get("n_saines")), " images (12 classes). "
         "Ce déséquilibre justifie le suivi du F1 macro et du F1 par classe ; nous n'avons pas rééchantillonné "
         "les données, car même la plus petite classe compte plusieurs centaines d'images et le découpage "
         "stratifié garantit sa présence dans les trois jeux.")
    rp.figure("effectifs_classes.png", "Effectif des 38 classes (en rouge : feuilles saines).", 13.5)
    rp.titre("2.4 Découpage train / validation / test", 2)
    rp.p("Le découpage est fait une seule fois, de façon ", ("g", "stratifiée par classe"), " (fonction "
         "train_test_split de scikit-learn, graine 42) : 70 % pour l'entraînement, 15 % pour la validation "
         "(choix des hyperparamètres, de l'époque et du modèle) et 15 % pour le test (évaluation finale, "
         "utilisé une seule fois). Les listes de fichiers sont enregistrées dans results/splits/*.csv et "
         "versionnées dans le dépôt, ce qui rend le découpage exactement reproductible (", rp.ref_tab(), ").")
    rp.tableau(["Jeu", "Images", "Part", "Usage"],
               [["Entraînement", nb(e.get("n_train")), "70 %", "apprentissage des poids"],
                ["Validation", nb(e.get("n_val")), "15 %", "choix de l'époque, des réglages et du modèle"],
                ["Test", nb(e.get("n_test")), "15 %", "évaluation finale, une seule fois"],
                ["Total", nb(e.get("n_images")), "100 %", ""]],
               "Découpage stratifié des données (graine 42)", largeurs=[3.5, 2.5, 2, 8])
    rp.p(("g", "Limite connue. "), "PlantVillage contient plusieurs photos d'une même feuille physique. "
         "Un découpage image par image, comme celui demandé par le sujet, peut donc placer deux vues d'une même "
         "feuille dans l'entraînement et dans le test, ce qui rend l'estimation de test optimiste. Le dépôt "
         "officiel du jeu fournit désormais des métadonnées de regroupement par feuille ; un découpage par "
         "feuille est une amélioration possible (section 7).")
    rp.titre("2.5 Prétraitements et augmentation de données", 2)
    rp.p("Toutes les images sont converties en RGB, redimensionnées en 224 × 224 (taille d'entrée des réseaux "
         "pré-entraînés), mises à l'échelle [0, 1] puis normalisées avec la moyenne et l'écart-type d'ImageNet "
         "(0,485 ; 0,456 ; 0,406 et 0,229 ; 0,224 ; 0,225). Le même prétraitement est utilisé pour tous les "
         "modèles et reproduit à l'identique dans l'application. Pour information, la moyenne mesurée sur "
         "PlantVillage est ", str(e.get("moyenne_rgb")) if e.get("moyenne_rgb") else None,
         " et l'écart-type ", str(e.get("ecart_type_rgb")) if e.get("ecart_type_rgb") else None, ".")
    rp.p("Sur l'entraînement uniquement, l'augmentation de données simule les variations d'une prise de vue "
         "réelle sans changer la maladie : recadrage aléatoire (70 à 100 % de la surface), retournements "
         "horizontal et vertical (une feuille n'a pas d'orientation privilégiée), rotation de ±20°, variations "
         "de luminosité, de contraste et de saturation (±25 %) et légère variation de teinte (±0,03). La teinte "
         "reste peu modifiée, car la couleur des lésions est un indice de diagnostic.")


def methodes(rp: Rapport, res: Resultats):
    rp.titre("3. Méthodes", saut=True)
    rp.p(f"La {rp.ref_fig()} résume la chaîne de traitement, des images brutes à l'application déployée.")
    rp.figure("schema_pipeline.png", "Chaîne de traitement du projet.", 16)
    rp.titre("3.1 CNN de référence conçu par l'équipe", 2)
    rp.p(f"Le modèle de référence (", rp.ref_fig(), ") reprend le motif des TP02 et TP03 : quatre blocs "
         "convolutifs, chacun composé de deux convolutions 3 × 3 suivies d'une normalisation par lot "
         "(BatchNorm) et d'une activation ReLU, puis d'un max-pooling 2 × 2. Le nombre de filtres double à chaque "
         "bloc (32, 64, 128, 256) pendant que la résolution est divisée par deux (224 → 14). Un pooling global "
         "moyen remplace les grandes couches denses, ce qui limite le nombre de paramètres (",
         nb(res.metrique("cnn_aug", "parametres") or res.metrique("cnn_sans_aug", "parametres")),
         ") et le sur-apprentissage ; un Dropout de 0,4 précède la couche linéaire finale à 38 sorties.")
    rp.figure("schema_cnn_simple.png", "Architecture du CNN de référence.", 16)
    rp.titre("3.2 Transfer learning : ResNet18 et MobileNetV3", 2)
    rp.p("Nous utilisons deux réseaux pré-entraînés sur ImageNet (torchvision) : ", ("g", "ResNet18"),
         " (He et al., 2016), réseau résiduel de 18 couches utilisé au TP04 (11,2 millions de paramètres), et ",
         ("g", "MobileNetV3-Large"), " (Howard et al., 2019), conçu pour les téléphones grâce aux convolutions "
         "séparables en profondeur (environ 4,2 millions de paramètres ; bonus du sujet). Dans les deux cas, la "
         "dernière couche est remplacée par une couche linéaire à 38 sorties.")
    rp.p("L'entraînement se fait en deux phases, comme au TP04 : (1) pendant 2 époques, seul le classifieur est "
         "entraîné, le reste du réseau étant gelé, ce qui évite de détruire les filtres pré-entraînés avec des "
         "gradients aléatoires ; (2) tout le réseau est ensuite affiné (fine-tuning) avec un taux "
         "d'apprentissage dix fois plus faible pour ResNet18 (1e-4) et cinq fois plus faible pour MobileNetV3 (2e-4).")
    rp.titre("3.3 Hyperparamètres et protocole", 2)
    rp.p(f"Le {rp.ref_tab()} donne les réglages. Tous les modèles utilisent l'optimiseur AdamW, une décroissance "
         "cosinus du taux d'apprentissage, l'entropie croisée avec lissage des étiquettes (0,1), la précision "
         "mixte sur GPU, et l'arrêt anticipé sur la précision de validation. Le poids conservé est celui de la "
         "meilleure époque en validation. Une seule modification est testée à la fois (section 4.1).")
    hp = config.HYPERPARAMS
    rp.tableau(["Paramètre", "CNN de référence", "ResNet18", "MobileNetV3"],
               [["Initialisation", "aléatoire", "ImageNet", "ImageNet"],
                ["Époques max. (dont gelées)", f"{hp['cnn_simple']['epochs']} (0)",
                 f"{hp['resnet18']['epochs']} ({hp['resnet18']['epochs_geles']})",
                 f"{hp['mobilenet_v3']['epochs']} ({hp['mobilenet_v3']['epochs_geles']})"],
                ["Taux d'apprentissage", "1e-3", "1e-3 puis 1e-4", "1e-3 puis 2e-4"],
                ["Taille de lot", "64", "64", "64"],
                ["Décroissance des poids", "1e-4", "1e-4", "1e-4"],
                ["Arrêt anticipé (patience)", hp["cnn_simple"]["patience"], hp["resnet18"]["patience"],
                 hp["mobilenet_v3"]["patience"]],
                ["Taille d'entrée", "224 × 224", "224 × 224", "224 × 224"],
                ["Lissage des étiquettes", "0,1", "0,1", "0,1"]],
               "Hyperparamètres d'entraînement", largeurs=[5, 3.8, 3.8, 3.8])
    rp.titre("3.4 Matériel et logiciels", 2)
    mat = res.mat
    rp.p("Les entraînements ont été exécutés sur ", mat.get("gpu"), " (Kaggle Notebooks, offre gratuite), avec "
         "Python ", mat.get("python"), ", PyTorch ", mat.get("torch"), " et torchvision ", mat.get("torchvision"),
         ". Les temps d'inférence sont mesurés sur CPU (une image à la fois, moyenne de 100 passages après 10 "
         "passages de chauffe), car l'application gratuite ne dispose que d'un CPU. Le code est organisé en "
         "scripts réutilisables (src/) appelés par trois notebooks exécutés (notebooks/).")


def objectif_95(acc):
    if acc is None:
        return None
    if acc >= 0.95:
        return ("g", "dépasse l'objectif de 95 % fixé par le sujet")
    return ("g", "reste sous l'objectif de 95 % fixé par le sujet (écart discuté en sections 5 et 7)")


def _h(res, x, col, i=-1):
    h = res.hist.get(x)
    return None if h is None or h.empty else float(h[col].iloc[i])


def _ep_seuil(res, x, seuil=0.99):
    h = res.hist.get(x)
    if h is None or h.empty:
        return None
    ok = h[h["acc_val"] >= seuil]
    return int(ok["epoque"].iloc[0]) if len(ok) else None


def texte_courbes(rp: Rapport, res: Resultats):
    if any(res.hist.get(x) is None for x in ORDRE_EXP):
        rp.p("Commentaire des courbes : ", None)
        return
    v1, v2 = _h(res, "cnn_sans_aug", "acc_val"), _h(res, "cnn_aug", "acc_val")
    g1 = _h(res, "cnn_sans_aug", "acc_train") - v1
    g2 = _h(res, "cnn_aug", "acc_train") - v2
    rp.p(("g", "CNN de référence (E1, E2). "), "Les deux versions convergent lentement : la précision de validation "
         "vaut ", pct(_h(res, "cnn_sans_aug", "acc_val", 0)), " (E1) et ", pct(_h(res, "cnn_aug", "acc_val", 0)),
         " (E2) après une époque, dépasse 99 % à l'époque ", nb(_ep_seuil(res, "cnn_sans_aug")), " (E1) et ",
         nb(_ep_seuil(res, "cnn_aug")), " (E2), puis plafonne. Les courbes de validation oscillent pendant les "
         "dix premières époques, puis se stabilisent quand le taux d'apprentissage décroît (schéma cosinus).")
    if v2 >= v1:
        rp.p("L'augmentation de données améliore la précision de validation (", pct(v1), " sans, ", pct(v2), " avec).")
    else:
        rp.p("Contrairement à ce que l'on pouvait attendre, ", ("g", "l'augmentation de données n'améliore pas la "
             "précision de validation"), " : ", pct(v2), " avec augmentation contre ", pct(v1), " sans. Sans "
             "augmentation, il n'y a presque pas de sur-apprentissage : l'écart final entre entraînement et validation "
             "n'est que de ", f"{100 * g1:.2f} point".replace(".", ","), ". La raison est que les images de validation "
             "et de test ressemblent beaucoup aux images d'entraînement (même fond, même cadrage, même éclairage) : "
             "le réseau n'a pas besoin d'apprendre à résister aux variations de prise de vue pour réussir sur ce test. "
             "Avec augmentation, la précision d'entraînement (mesurée sur des images déformées) reste même "
             f"{abs(100 * g2):.2f} point".replace(".", ","), " sous celle de validation : la tâche d'entraînement est "
             "plus difficile, ce qui ralentit aussi l'apprentissage (", nb(res.hist["cnn_aug"]["duree_s"].mean(), 0), " s par époque contre ",
             nb(res.hist["cnn_sans_aug"]["duree_s"].mean(), 0), " s). L'augmentation reste justifiée pour "
             "l'application, car elle prépare le réseau aux photos prises au téléphone, qui ne sont pas représentées "
             "dans le jeu de test (section 5.4).")
    rp.p(("g", "Modèles pré-entraînés (E3, E4). "), "Dès la première époque, avec la seule tête entraînée, MobileNetV3 "
         "atteint ", pct(_h(res, "mobilenet_v3", "acc_val", 0)), " et ResNet18 ", pct(_h(res, "resnet18", "acc_val", 0)),
         " en validation, contre ", pct(_h(res, "cnn_aug", "acc_val", 0)), " pour le CNN de référence. Le passage au "
         "fine-tuning (trait pointillé, époque 3) produit le saut principal : ", pct(_h(res, "mobilenet_v3", "acc_val", 2)),
         " pour MobileNetV3 et ", pct(_h(res, "resnet18", "acc_val", 2)), " pour ResNet18. Les filtres appris sur "
         "ImageNet (bords, textures, couleurs) sont donc directement utiles, et le fine-tuning les adapte aux lésions. "
         "En 10 époques, les deux réseaux dépassent le CNN de référence entraîné pendant 25 époques.")
    derniere = all(_h(res, x, "acc_val") >= res.hist[x]["acc_val"].max() - 1e-9 for x in ORDRE_EXP)
    if derniere:
        rp.p("Pour les quatre expériences, la meilleure précision de validation est obtenue à la dernière époque : "
             "l'arrêt anticipé ne s'est pas déclenché. Quelques époques de plus pourraient encore apporter un gain, "
             "mais il serait très faible, car les courbes sont déjà presque plates au-dessus de 99,5 %.")


def texte_compromis(rp: Rapport, res: Resultats):
    g = res.metrique
    if g("mobilenet_v3", "accuracy") is None or g("resnet18", "accuracy") is None:
        rp.p("Commentaire du compromis : ", None)
        return
    rp.p("Les quatre modèles dépassent largement l'objectif de 95 %, et l'écart entre eux est faible : ",
         f"{100 * (g('mobilenet_v3', 'accuracy') - g('cnn_aug', 'accuracy')):.2f} point".replace(".", ","),
         " seulement sépare le meilleur modèle du CNN de référence avec augmentation. MobileNetV3 obtient la "
         "meilleure précision (", pct(g("mobilenet_v3", "accuracy")), ") et le meilleur F1 macro (",
         pct(g("mobilenet_v3", "f1_macro")), ") tout en étant le plus rapide : ", nb(g("mobilenet_v3", "temps_onnx_ms"), 1),
         " ms par image avec ONNX Runtime, soit ", nb(g("resnet18", "temps_onnx_ms") / g("mobilenet_v3", "temps_onnx_ms"), 1),
         " fois moins que ResNet18, pour un fichier ", nb(g("resnet18", "taille_onnx_mo") / g("mobilenet_v3", "taille_onnx_mo"), 1),
         " fois plus petit (", nb(g("mobilenet_v3", "taille_onnx_mo"), 1), " Mo contre ", nb(g("resnet18", "taille_onnx_mo"), 1),
         " Mo). Il n'y a donc pas de compromis à faire : MobileNetV3 est le meilleur sur les quatre critères sauf la "
         "taille, où seul le CNN de référence fait mieux.")
    rp.p("Le CNN de référence illustre qu'un faible nombre de paramètres ne garantit pas la rapidité : avec ",
         nb(g("cnn_aug", "parametres")), " paramètres (3,6 fois moins que MobileNetV3), il est le plus lent (",
         nb(g("cnn_aug", "temps_onnx_ms"), 1), " ms par image). Ses convolutions 3 × 3 complètes travaillent à pleine "
         "résolution (32 filtres sur 224 × 224, puis 64 filtres sur 112 × 112) : d'après notre calcul, il effectue "
         "environ 2,6 milliards de multiplications-additions par image, contre environ 0,22 milliard pour MobileNetV3, "
         "dont les convolutions séparables en profondeur réduisent fortement le nombre d'opérations. C'est ce nombre "
         "d'opérations, et non le nombre de paramètres, qui détermine le temps de calcul sur CPU.")


def texte_confusions(rp: Rapport, res: Resultats):
    if res.conf is None or res.malade_saine is None:
        rp.p("Commentaire des confusions : ", None)
        return
    c = res.conf
    mais = c[c["classe_reelle"].str.startswith("Corn") & c["classe_predite"].str.startswith("Corn")]["nombre"].sum()
    mildiou = c[c["classe_reelle"].str.contains("Late_blight") & c["classe_predite"].str.contains("Late_blight")
                & ~c["meme_culture"]]["nombre"].sum()
    n_err = int(res.m.get("nb_erreurs") or 0)
    rp.p("Sur le modèle retenu, la confusion dominante est celle du maïs : cercosporiose et helminthosporiose "
         "sont confondues ", nb(mais), " fois sur ", nb(n_err), " erreurs, dans les deux sens. Les deux maladies "
         "produisent des lésions allongées grises à brunes parallèles aux nervures, et la classe cercosporiose est "
         "aussi parmi les dix plus petites du jeu (513 images) : c'est la classe au F1 le plus faible pour trois des quatre modèles. "
         "Le mildiou de la tomate et celui de la pomme de terre sont confondus ", nb(mildiou), " fois, bien qu'il "
         "s'agisse de cultures différentes : les deux sont causés par le même agent (Phytophthora infestans) et "
         "produisent des lésions brunes très semblables.")
    ms, sm = res.malade_saine, res.saine_malade
    rp.p("L'erreur la plus grave, prédire « saine » pour une feuille malade, se produit ", nb(len(ms)),
         " fois sur ", nb(res.m.get("n_test")), " images de test (",
         ", ".join(f"{nom_court(r.classe)} prédite saine, confiance {pct(r.confiance, 0)}" for r in ms.itertuples())
         or "aucune", "). L'erreur inverse, une feuille saine prédite malade, se produit ", nb(len(sm)), " fois.")


def texte_seuil(rp: Rapport, res: Resultats):
    if not res.seuils:
        return
    s = config.SEUIL_CONFIANCE
    j, e, n = res.seuils[s]
    rp.p("Pour fixer le seuil de l'application, nous avons mesuré son effet sur le jeu de test (",
         rp.ref_tab(), ") : avec un seuil de ", f"{s:.0%}", ", l'application répondrait « image non reconnue » pour ",
         nb(e), " des ", nb(n), " erreurs, au prix de seulement ", pct(j), " des bonnes réponses. Un seuil plus "
         "élevé écarte davantage d'erreurs mais rejette plus de bonnes réponses ; 60 % est un compromis raisonnable.")
    rp.tableau(["Seuil", "Bonnes réponses rejetées", "Erreurs signalées"],
               [[f"{t:.0%}", pct(v[0]), f"{v[1]} / {v[2]}"] for t, v in sorted(res.seuils.items())],
               "Effet du seuil de confiance sur le jeu de test (modèle retenu)", largeurs=[3, 5, 5])


def texte_exemples_erreurs(rp: Rapport, res: Resultats):
    if res.retenu != "mobilenet_v3" or res.pred is None:
        rp.p("Commentaire des exemples d'erreurs : ", None)
        return
    rp.puces([
        [("g", "Mildiou de la tomate prédit « sain » (93 %). "), "C'est l'erreur la plus confiante et la plus grave. "
         "Sur cette photo, la feuille ne présente aucune lésion visible : la maladie n'est peut-être pas encore "
         "visible sur la face photographiée, ou l'image est mal étiquetée. Aucun modèle visuel ne peut corriger ce cas."],
        [("g", "Maïs : helminthosporiose et cercosporiose (7 images sur 16). "), "Les feuilles portent à la fois de "
         "petites taches et des lésions allongées ; même pour un œil humain, la limite entre les deux maladies n'est "
         "pas nette sur ces images."],
        [("g", "Mildiou de la pomme de terre prédit « mildiou de la tomate » (55 %). "), "La feuille est entièrement "
         "nécrosée et recroquevillée : sa forme, qui permet de reconnaître la culture, a disparu, et il ne reste que "
         "le symptôme, commun aux deux cultures."],
        [("g", "Mildiou de la tomate prédit « cladosporiose » (58 %). "), "L'image est floue : les détails de texture "
         "qui distinguent les deux maladies sont perdus."],
    ])
    j, e, n = res.seuils[config.SEUIL_CONFIANCE]
    rp.p("La plupart de ces erreurs ont une confiance faible : sur l'ensemble du test, ", nb(e), " des ", nb(n),
         " erreurs sont sous le seuil de 60 % et seraient donc signalées à l'utilisateur par le message "
         "« image non reconnue » au lieu d'un diagnostic faux.")


def texte_bilan(rp: Rapport, res: Resultats):
    g = res.metrique
    items = ["Le transfer learning est l'élément le plus efficace : en 10 époques, MobileNetV3 et ResNet18 dépassent "
             "le CNN de référence entraîné pendant 25 époques, en environ 40 minutes d'entraînement contre 69 à 104 "
             "minutes pour le CNN."]
    if g("cnn_aug", "accuracy") is not None and g("cnn_aug", "accuracy") < g("cnn_sans_aug", "accuracy"):
        items.append("L'augmentation de données n'a pas amélioré le résultat sur le test de PlantVillage, trop "
                     "semblable aux images d'entraînement pour en tirer profit ; son intérêt se mesure plutôt sur des "
                     "photos réelles.")
    items += ["Le petit CNN conçu par l'équipe atteint déjà plus de 99 % : PlantVillage est un jeu « facile », "
              "ce qui invite à la prudence sur la portée de ces chiffres.",
              "L'export ONNX donne des prédictions identiques à PyTorch et une application légère, sans PyTorch.",
              "Difficulté rencontrée : la mise en place de l'environnement Kaggle (vérification du téléphone pour "
              "activer le GPU et Internet, ajout du jeu de données au notebook) a demandé plusieurs essais.",
              "La généralisation aux photos réelles reste la principale faiblesse : le modèle n'a jamais vu de fond "
              "naturel pendant l'entraînement."]
    rp.puces(items)


def experiences(rp: Rapport, res: Resultats):
    rp.titre("4. Expériences et résultats", saut=True)
    rp.titre("4.1 Tableau de toutes les expériences", 2)
    rp.p(f"Le {rp.ref_tab()} rassemble les expériences, dans l'ordre où elles ont été menées. Les précisions de "
         "ce tableau sont mesurées sur le jeu de ", ("g", "validation"), " : elles ont servi à prendre les décisions.")
    lignes = []
    if res.exps is not None and len(res.exps):
        d = res.exps.drop_duplicates("experience", keep="last").set_index("experience")
        noms = [x for x in ORDRE_EXP if x in d.index] + [x for x in d.index if x not in ORDRE_EXP]
        for x in noms:
            r = d.loc[x]
            lignes.append([NOMS_EXP.get(x, x), "oui" if r["augmentation"] else "non", nb(r["parametres"]),
                           f"{int(r['meilleure_epoque'])}/{int(r['epoques_faites'])}", pct(r["acc_train"]),
                           pct(r["acc_val"]), nb(r["duree_min"], 1)])
    else:
        lignes = [[NOMS_EXP[x], "non" if x == "cnn_sans_aug" else "oui", None, None, None, None, None]
                  for x in ORDRE_EXP]
    rp.tableau(["Expérience", "Augm.", "Paramètres", "Meilleure ép.", "Acc. train", "Acc. val.", "Durée (min)"],
               lignes, "Toutes les expériences (précisions mesurées sur le jeu de validation)",
               largeurs=[5.4, 1.4, 2.2, 2, 1.9, 1.9, 1.6], taille=8.5)
    rp.p("Chaque expérience ne change qu'un élément par rapport à la précédente : E2 ajoute l'augmentation de "
         "données au CNN de E1 ; E3 remplace le CNN par un ResNet18 pré-entraîné ; E4 teste un réseau plus "
         "léger avec le même protocole.")
    rp.titre("4.2 Courbes d'apprentissage", 2)
    rp.p(f"Les figures {rp.n_fig + 1} à {rp.n_fig + 4} montrent l'évolution de la perte et de la précision. "
         "L'écart entre les courbes d'entraînement et de validation mesure le sur-apprentissage.")
    for x in ORDRE_EXP:
        rp.figure(f"courbes_{x}.png", f"Courbes d'apprentissage – {NOMS_EXP[x]}.", 15.5)
    texte_courbes(rp, res)
    rp.titre("4.3 Résultats sur le jeu de test et comparaison des modèles", 2)
    rp.p(f"Le {rp.ref_tab()} compare les modèles sur le jeu de ", ("g", "test"), " (", nb(res.m.get("n_test")),
         " images jamais vues pendant l'entraînement ni pendant les choix), selon les quatre critères du sujet : "
         "précision, F1 (macro et classe la plus faible), temps d'inférence sur CPU et taille du fichier.")
    lignes = []
    for x in ORDRE_EXP:
        g = lambda k: res.metrique(x, k)
        lignes.append([NOMS_EXP[x], pct(g("accuracy")), pct(g("f1_macro")), pct(g("f1_min")),
                       nb(g("temps_cpu_ms"), 1), nb(g("temps_onnx_ms"), 1), nb(g("taille_pt_mo"), 1),
                       nb(g("taille_onnx_mo"), 1)])
    rp.tableau(["Modèle", "Précision", "F1 macro", "F1 min.", "CPU PyTorch (ms)", "CPU ONNX (ms)",
                "Taille .pt (Mo)", "Taille .onnx (Mo)"], lignes,
               "Comparaison des modèles sur le jeu de test (temps par image sur CPU)",
               largeurs=[4.6, 1.7, 1.7, 1.6, 1.8, 1.7, 1.6, 1.6], taille=8)
    m = res.m
    rp.p("Le modèle retenu pour l'application est ", ("g", NOMS_EXP.get(res.retenu, res.retenu) if res.retenu
                                                       else None),
         ". Il atteint ", pct(m.get("accuracy")), " de précision et ", pct(m.get("f1_macro")),
         " de F1 macro sur le test, ce qui ", objectif_95(m.get("accuracy")), ". La règle de choix, fixée avant de regarder le test, est la "
         "suivante : parmi les modèles qui dépassent 95 %, prendre le meilleur F1 macro et, à 0,5 point près, "
         "le plus rapide sur CPU, car l'application gratuite tourne sur un processeur partagé.")
    texte_compromis(rp, res)
    rp.titre("4.4 F1-score par classe", 2)
    rp.p(f"La {rp.ref_fig()} détaille le F1 de chaque classe pour le modèle retenu. La classe la plus faible est ",
         m.get("classe_f1_min"), " (F1 = ", pct(m.get("f1_min")), "). Le tableau complet (précision, rappel, "
         "F1, effectif) figure en annexe B.")
    rp.figure(f"f1_classes_{res.retenu or 'modele'}.png", "F1-score par classe sur le jeu de test (modèle retenu).", 12)
    rp.titre("4.5 Vérification de l'export ONNX", 2)
    o = res.onnx
    rp.p("Le modèle retenu est exporté au format ONNX (opset ", o.get("opset"), ", entrée « image » de taille "
         "variable en lot). Sur ", nb(o.get("n_images_verif")), " images de test, l'écart maximal entre les "
         "sorties de PyTorch et d'ONNX Runtime est de ", f"{o['ecart_max_logits']:.1e}" if o.get(
             "ecart_max_logits") is not None else None, " et ", pct(o.get("accord_predictions"), 1),
         " des prédictions sont identiques. L'application peut donc utiliser ONNX Runtime seul, sans PyTorch.")


def erreurs(rp: Rapport, res: Resultats):
    m = res.m
    rp.titre("5. Analyse des erreurs", saut=True)
    rp.titre("5.1 Matrice de confusion", 2)
    rp.p(f"La {rp.ref_fig()} présente la matrice de confusion du modèle retenu sur le test (lignes : classe réelle ; "
         "colonnes : classe prédite ; les traits gris séparent les cultures). Sur ", nb(m.get("n_test")),
         " images, le modèle commet ", nb(m.get("nb_erreurs")), " erreurs, dont ", nb(m.get("erreurs_meme_culture")),
         " entre deux classes de la même culture.")
    rp.figure(f"matrice_confusion_{res.retenu or 'modele'}.png",
              "Matrice de confusion sur le jeu de test (couleur : proportion de la classe réelle ; nombres : "
              "effectifs hors diagonale).", 16)
    rp.titre("5.2 Confusions entre maladies d'une même culture", 2)
    lignes = []
    if res.conf is not None and len(res.conf):
        for _, r in res.conf.head(10).iterrows():
            lignes.append([nom_court(r["classe_reelle"]), nom_court(r["classe_predite"]), int(r["nombre"]),
                           pct(r["taux"], 1), "oui" if r["meme_culture"] else "non"])
    else:
        lignes = [[None, None, None, None, None]] * 3
    rp.p(f"Le {rp.ref_tab()} liste les couples de classes les plus souvent confondus.")
    rp.tableau(["Classe réelle", "Classe prédite", "Nombre", "Taux", "Même culture"], lignes,
               "Couples de classes les plus confondus sur le jeu de test (modèle retenu)",
               largeurs=[5.2, 5.2, 1.8, 1.8, 2.2], taille=8.5)
    rp.p("Les confusions attendues concernent des maladies aux symptômes proches sur la même feuille : chez la "
         "tomate, l'alternariose (taches brunes à anneaux concentriques), la septoriose (petites taches à centre "
         "clair) et la tache cible se ressemblent à un stade précoce ; chez le maïs, la cercosporiose et "
         "l'helminthosporiose produisent toutes deux des lésions allongées grises ; le mildiou de la pomme de "
         "terre et de la tomate est causé par le même agent (Phytophthora infestans). Ces erreurs sont les plus "
         "coûteuses en pratique, car elles orientent vers un mauvais traitement, mais elles restent dans la "
         "bonne culture.")
    texte_confusions(rp, res)
    rp.titre("5.3 Exemples d'erreurs commentés", 2)
    rp.p(f"La {rp.ref_fig()} montre les erreurs commises avec la plus grande confiance. Une confiance élevée sur une "
         "erreur est plus préoccupante qu'une hésitation, car l'utilisateur n'a aucun signal d'alerte. "
         "En moyenne, la confiance vaut ", pct(m.get("confiance_moy_correct"), 1), " sur les prédictions justes "
         "et ", pct(m.get("confiance_moy_erreur"), 1), " sur les erreurs. La confiance des bonnes réponses "
         "plafonne autour de 90 % : c'est l'effet attendu du lissage des étiquettes (0,1), qui empêche le "
         "réseau de donner des probabilités proches de 100 %. Il ne faut donc pas lire 90 % comme une hésitation.")
    texte_seuil(rp, res)
    rp.figure(f"erreurs_{res.retenu or 'modele'}.png", "Erreurs du modèle retenu sur le test, triées par "
              "confiance décroissante.", 14)
    texte_exemples_erreurs(rp, res)
    rp.titre("5.4 Généralisation à des photos prises au téléphone", 2)
    re_ = res.reel
    rp.p("Pour tester la généralisation hors laboratoire, nous avons photographié ", nb(re_.get("n_photos")),
         " feuilles au téléphone, dans des conditions réelles (fond de sol ou de végétation, lumière naturelle, "
         "ombres, plusieurs feuilles parfois). Sur les ", nb(re_.get("n_etiquetees")), " photos dont la classe "
         "est connue, le modèle obtient ", pct(re_.get("accuracy"), 0), " de bonnes réponses pour la maladie et ",
         pct(re_.get("accuracy_culture"), 0), " pour la culture, avec une confiance moyenne de ",
         pct(re_.get("confiance_moyenne"), 0), " ; ", nb(re_.get("n_sous_seuil")), " photos passent sous le seuil "
         f"de {config.SEUIL_CONFIANCE:.0%}. Le détail est donné au ", rp.ref_tab(), f" et à la figure {rp.n_fig + 1}.")
    lignes = []
    if res.reel_df is not None:
        for _, r in res.reel_df.iterrows():
            lignes.append([r["fichier"], nom_court(r["classe_reelle"]) if r["classe_reelle"] != "inconnue" else "?",
                           nom_court(r["prediction"]), pct(r["confiance"], 0),
                           r.get("conditions", "") if isinstance(r.get("conditions", ""), str) else ""])
    else:
        lignes = [[None] * 5]
    rp.tableau(["Photo", "Classe réelle", "Prédiction", "Confiance", "Conditions de prise de vue"], lignes,
               "Prédictions sur des photos de feuilles prises au téléphone", largeurs=[2.6, 3.6, 3.6, 1.8, 4.6],
               taille=8)
    rp.figure("photos_reelles.png", "Photos prises au téléphone et prédictions du modèle (vert : juste ; "
              "rouge : faux).", 15.5)
    rp.titre("5.5 Biais du fond uniforme et limites du modèle", 2)
    rp.p("La très bonne précision de test et la baisse observée sur les photos réelles s'expliquent par le mode "
         "de constitution de PlantVillage. Toutes les images partagent le même fond, le même cadrage (une feuille "
         "centrée) et un éclairage homogène : le jeu de test ressemble donc beaucoup au jeu d'entraînement. "
         "Le réseau peut apprendre des indices qui ne sont pas la maladie elle-même (couleur ou texture du "
         "fond, ombre portée, position de la feuille), car ces indices sont corrélés aux classes à l'intérieur "
         "du jeu. Sur une photo prise au champ, ces indices disparaissent ou changent, et la prédiction se "
         "dégrade. Mohanty et al. (2016) ont observé une chute de précision du même ordre sur des images issues "
         "d'autres sources, et le jeu PlantDoc (Singh et al., 2020), photographié en conditions réelles, a été "
         "créé précisément pour cette raison.")
    rp.p("Les principales limites sont donc : (1) la généralisation aux conditions de terrain ; (2) l'estimation "
         "de test probablement optimiste à cause des photos multiples d'une même feuille (section 2.4) ; (3) le "
         "domaine fermé : une culture ou une maladie absente des 38 classes recevra quand même une des 38 "
         "réponses, d'où l'intérêt du seuil de confiance ; (4) une seule feuille par image est supposée.")


def deploiement(rp: Rapport, res: Resultats):
    rp.titre("6. Déploiement", saut=True)
    rp.titre("6.1 Technologie choisie", 2)
    rp.p("Nous avons retenu ", ("g", "Hugging Face Spaces avec Gradio"), ", solution recommandée par le sujet : "
         "hébergement gratuit (« CPU basic », 2 processeurs virtuels, 16 Go de mémoire), adresse publique, "
         "stockage des gros fichiers et interface utilisable sur téléphone (dépôt d'image ou appareil photo). "
         "Le modèle est servi au format ONNX avec onnxruntime : PyTorch n'est pas installé sur le serveur, ce "
         f"qui rend la construction du Space rapide et l'inférence légère. Le {rp.ref_tab()} résume les "
         "alternatives envisagées.")
    rp.tableau(["Technologie", "Avantage", "Raison de ne pas la retenir"],
               [["HF Spaces + Gradio", "simple, gratuit, gros fichiers, lien public", "retenue"],
                ["Streamlit Community Cloud", "mise à jour à chaque git push", "ressources plus limitées"],
                ["Render + FastAPI", "vraie API REST", "mise en veille rapide, peu de mémoire"],
                ["GitHub Pages + ONNX Runtime Web", "aucun serveur", "modèle téléchargé par chaque visiteur, JavaScript"]],
               "Technologies de déploiement envisagées", largeurs=[4.4, 5.6, 6], align_num=False)
    rp.titre("6.2 Architecture de l'application", 2)
    rp.p(f"La {rp.ref_fig()} présente l'architecture. Le fichier app.py charge une fois au démarrage le modèle "
         "(modele.onnx) et le fichier classes.json, qui contient l'ordre des classes, leur traduction française "
         "(culture et maladie), la taille d'entrée, la normalisation et le seuil de confiance. La fonction "
         "pretraiter() reproduit exactement le prétraitement d'évaluation (orientation EXIF, RGB, 224 × 224, "
         "normalisation ImageNet). La fonction diagnostiquer() exécute le modèle, applique le softmax et renvoie "
         "les trois diagnostics les plus probables ainsi qu'un texte indiquant la culture, la maladie et la "
         f"confiance. Si la confiance maximale est inférieure à {config.SEUIL_CONFIANCE:.0%}, l'application affiche "
         "« image non reconnue » et des conseils de prise de vue (bonus du sujet).")
    rp.figure("schema_application.png", "Architecture de l'application déployée.", 15.5)
    rp.titre("6.3 Captures d'écran", 2)
    rp.p(f"Les figures {rp.n_fig + 1} et {rp.n_fig + 2} montrent l'application en ligne avec une image du jeu de "
         "test, puis avec une photo prise au téléphone.")
    rp.figure("capture_app_1.png", "Application en ligne : diagnostic d'une image d'exemple.", 15)
    rp.figure("capture_app_2.png", "Application en ligne : photo prise au téléphone.", 15)
    rp.titre("6.4 Lien public et temps de réponse", 2)
    a = res.app
    rp.p("L'application est accessible à l'adresse : ", ("g", config.LIEN_APP), ". Le temps de réponse a été "
         "mesuré depuis un poste client avec gradio_client (script src/mesurer_app.py) sur ", nb(a.get("n")),
         " requêtes successives : médiane ", nb(a.get("mediane_s"), 2), " s, 95e centile ", nb(a.get("p95_s"), 2),
         " s. Le premier appel après une période d'inactivité a pris ", nb(a.get("premier_appel_s"), 1),
         " s, à cause du réveil du Space. Le calcul du modèle lui-même ne représente que ",
         nb(res.onnx.get("temps_onnx_ms"), 0), " ms environ ; le reste correspond au réseau et à la file "
         "d'attente de Gradio.")


def conclusion(rp: Rapport, res: Resultats):
    m = res.m
    rp.titre("7. Conclusion et perspectives", saut=True)
    rp.titre("7.1 Bilan chiffré", 2)
    rp.p("Nous avons construit un classifieur de 38 maladies des plantes et l'avons déployé gratuitement. "
         "Le CNN de référence atteint ", pct(res.metrique("cnn_aug", "accuracy")), " de précision de test ; le "
         "modèle retenu (", NOMS_EXP.get(res.retenu, res.retenu) if res.retenu else None, ") atteint ",
         pct(m.get("accuracy")), " (F1 macro ", pct(m.get("f1_macro")), "), pour ", nb(res.onnx.get("taille_onnx_mo"), 1),
         " Mo et ", nb(res.onnx.get("temps_onnx_ms"), 1), " ms par image sur CPU ; ce résultat ",
         objectif_95(m.get("accuracy")), ". Sur des photos prises au téléphone, la précision tombe à ", pct(res.reel.get("accuracy"), 0),
         ", ce qui confirme que la performance mesurée sur PlantVillage ne se transpose pas directement au champ.")
    rp.titre("7.2 Ce qui a marché, ce qui n'a pas marché", 2)
    texte_bilan(rp, res)
    rp.titre("7.3 Améliorations possibles", 2)
    rp.puces([
        "Découper les données par feuille physique (métadonnées de regroupement du dépôt officiel) pour une "
        "estimation de test non biaisée.",
        "Ajouter à l'entraînement des images de terrain (PlantDoc) ou des fonds variés par incrustation de la "
        "version « segmented » sur des fonds naturels.",
        "Visualiser les zones utilisées par le réseau (Grad-CAM) pour vérifier qu'il regarde les lésions et "
        "non le fond.",
        "Calibrer les probabilités (temperature scaling) pour rendre le seuil « image non reconnue » plus fiable, "
        "et ajouter une détection explicite des images hors domaine.",
        "Quantifier le modèle ONNX en INT8 pour un usage hors ligne sur téléphone.",
    ])
    rp.titre("7.4 Répartition du travail", 2)
    rp.tableau(["Tâche", config.PRENOM_NOM1, config.PRENOM_NOM2],
               [["Exploration des données et découpage", "✔", ""],
                ["CNN de référence et augmentation", "✔", ""],
                ["Transfer learning (ResNet18, MobileNetV3)", "", "✔"],
                ["Évaluation et analyse des erreurs", "✔", "✔"],
                ["Photos réelles", "✔", "✔"],
                ["Export ONNX, application et déploiement", "", "✔"],
                ["Dépôt GitHub et README", "", "✔"],
                ["Rédaction du rapport", "✔", "✔"]],
               "Répartition du travail dans l'équipe", largeurs=[8.4, 3.8, 3.8])
    rp.a_completer("Adapter la répartition à ce que chacun a réellement fait.")


def references(rp: Rapport):
    rp.titre("Références", saut=True)
    refs = [
        "Hughes, D. P. et Salathé, M. (2015). An open access repository of images on plant health to enable the "
        "development of mobile disease diagnostics. arXiv:1511.08060.",
        "Mohanty, S. P., Hughes, D. P. et Salathé, M. (2016). Using deep learning for image-based plant disease "
        "detection. Frontiers in Plant Science, 7, 1419. https://doi.org/10.3389/fpls.2016.01419",
        "Singh, D., Jain, N., Jain, P., Kayal, P., Kumawat, S. et Batra, N. (2020). PlantDoc: A dataset for visual "
        "plant disease detection. Proceedings of CoDS-COMAD 2020, 249–253. arXiv:1911.10317.",
        "He, K., Zhang, X., Ren, S. et Sun, J. (2016). Deep residual learning for image recognition. Proceedings "
        "of CVPR 2016, 770–778.",
        "Howard, A., Sandler, M., Chu, G., et al. (2019). Searching for MobileNetV3. Proceedings of ICCV 2019, "
        "1314–1324.",
        "Ioffe, S. et Szegedy, C. (2015). Batch normalization: Accelerating deep network training by reducing "
        "internal covariate shift. Proceedings of ICML 2015, 448–456.",
        "Loshchilov, I. et Hutter, F. (2019). Decoupled weight decay regularization. Proceedings of ICLR 2019.",
        "Szegedy, C., Vanhoucke, V., Ioffe, S., Shlens, J. et Wojna, Z. (2016). Rethinking the Inception "
        "architecture for computer vision. Proceedings of CVPR 2016 (lissage des étiquettes).",
        "PlantVillage dataset, copie Kaggle (abdallahalidev). "
        "https://www.kaggle.com/datasets/abdallahalidev/plantvillage-dataset (version « color »).",
        "Mohanty, S. P. PlantVillage-Dataset (dépôt officiel). https://github.com/spMohanty/PlantVillage-Dataset",
        "Paszke, A., et al. (2019). PyTorch: An imperative style, high-performance deep learning library. "
        "NeurIPS 2019. https://pytorch.org",
        "ONNX et ONNX Runtime. https://onnx.ai ; https://onnxruntime.ai",
        "Abid, A., et al. (2019). Gradio: Hassle-free sharing and testing of ML models in the wild. "
        "arXiv:1906.02569. https://www.gradio.app",
        "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. JMLR, 12, 2825–2830.",
        "Hugging Face Spaces. https://huggingface.co/spaces",
    ]
    for i, r in enumerate(refs, 1):
        par = rp.p(f"[{i}] {r}", align=WD_ALIGN_PARAGRAPH.LEFT, apres=4)
        par.paragraph_format.left_indent = Cm(0.8)
        par.paragraph_format.first_line_indent = Cm(-0.8)


def annexes(rp: Rapport, res: Resultats):
    rp.titre("Annexes", saut=True)
    rp.titre("Annexe A – Extraits de code importants", 2)
    rp.p(("g", "A.1 CNN de référence (src/models.py)"), align=WD_ALIGN_PARAGRAPH.LEFT)
    rp.code('''def bloc_conv(c_in, c_out):
    return nn.Sequential(
        nn.Conv2d(c_in, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.Conv2d(c_out, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.MaxPool2d(2))

class CNNSimple(nn.Module):
    def __init__(self, nb_classes=38, dropout=0.4):
        super().__init__()
        self.features = nn.Sequential(bloc_conv(3, 32), bloc_conv(32, 64),
                                      bloc_conv(64, 128), bloc_conv(128, 256))
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(nn.Flatten(), nn.Dropout(dropout), nn.Linear(256, nb_classes))
    def forward(self, x):
        return self.classifier(self.pool(self.features(x)))''')
    rp.p(("g", "A.2 Transfer learning en deux phases (src/train.py, extrait)"), align=WD_ALIGN_PARAGRAPH.LEFT)
    rp.code('''geler_backbone(modele, nom_modele, True)            # phase 1 : tête seule
opt, sched = nouvel_optimiseur(hp["lr"], e_geles)
for ep in range(1, hp["epochs"] + 1):
    if ep == e_geles + 1:                               # phase 2 : fine-tuning complet
        geler_backbone(modele, nom_modele, False)
        opt, sched = nouvel_optimiseur(hp["lr_finetune"], hp["epochs"] - e_geles)
    p_tr, a_tr = une_epoque(modele, dl_train, critere, dev, opt, scaler)
    p_va, a_va = une_epoque(modele, dl_val, critere, dev)
    sched.step()
    if a_va > meilleure:                                # sélection sur la VALIDATION
        meilleure = a_va; torch.save({...}, chemin_poids)''')
    rp.p(("g", "A.3 Prétraitement et inférence dans l'application (app/app.py)"), align=WD_ALIGN_PARAGRAPH.LEFT)
    rp.code('''def pretraiter(image):
    image = ImageOps.exif_transpose(image).convert("RGB").resize((224, 224), Image.BILINEAR)
    x = (np.asarray(image, dtype=np.float32) / 255.0 - MOYENNE) / ECART
    return x.transpose(2, 0, 1)[None, ...]

logits = session.run(None, {"image": pretraiter(image)})[0][0]
probas = np.exp(logits - logits.max()); probas /= probas.sum()
if probas.max() < SEUIL:  # 0.60
    texte = "Image non reconnue"''')
    rp.titre("Annexe B – Métriques détaillées par classe (jeu de test, modèle retenu)", 2)
    lignes = []
    if res.par_classe is not None:
        for c, r in res.par_classe.iterrows():
            lignes.append([nom_court(c), pct(r["precision"]), pct(r["recall"]), pct(r["f1-score"]), nb(r["support"])])
    else:
        lignes = [[nom_court(c), None, None, None, None] for c in CLASSES_FR]
    rp.tableau(["Classe", "Précision", "Rappel", "F1", "Effectif"], lignes,
               "Précision, rappel et F1 par classe sur le jeu de test", largeurs=[6.5, 2.4, 2.4, 2.4, 2], taille=8)
    rp.titre("Annexe C – Reproduire les résultats", 2)
    rp.code('''git clone <lien GitHub> && cd projet-c3-plantes
pip install -r requirements.txt
# données : voir data/README.md (ou Kaggle Notebooks, notebook kaggle_tout_en_un.ipynb)
python -m src.data                 # découpage figé (déjà fourni dans results/splits)
python -m src.explore
python -m src.train --modele cnn_simple --sans-augmentation --nom cnn_sans_aug
python -m src.train --modele cnn_simple --nom cnn_aug
python -m src.train --modele resnet18
python -m src.train --modele mobilenet_v3
python -m src.evaluate --toutes
python -m src.export_onnx --experience <modele_retenu> --app
python -m src.photos_reelles --experience <modele_retenu>
python -m src.make_report''')


# ======================================================================================
# Génération et conversion PDF
# ======================================================================================
def _soffice():
    for c in ("soffice", "libreoffice", r"C:\Program Files\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if shutil.which(c) or Path(c).exists():
            return shutil.which(c) or c
    return None


def mettre_a_jour_et_pdf(docx: Path) -> Path | None:
    """Met à jour la table des matières avec LibreOffice puis exporte le PDF.
    Sans LibreOffice : ouvrir le DOCX dans Word, F9 sur la table des matières, Fichier > Exporter > PDF."""
    exe = _soffice()
    if not exe:
        print("LibreOffice introuvable : exporter le PDF depuis Word (Fichier > Exporter > Créer un PDF).")
        return None
    macro = Path(__file__).with_name("_lo_update_toc.py")
    try:
        subprocess.run([sys_python_lo(), str(macro), str(docx), exe], check=True, timeout=300)
    except Exception as e:  # repli : conversion directe (table des matières non mise à jour)
        print("Mise à jour de la table des matières impossible :", e)
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
                       check=True, timeout=300)
    pdf = docx.with_suffix(".pdf")
    return pdf if pdf.exists() else None


def sys_python_lo():
    import sys
    return sys.executable


def generer(pdf: bool = True) -> Path:
    res = Resultats()
    rp = Rapport()
    page_de_titre(rp, res)
    resume(rp, res)
    introduction(rp, res)
    donnees(rp, res)
    methodes(rp, res)
    experiences(rp, res)
    erreurs(rp, res)
    deploiement(rp, res)
    conclusion(rp, res)
    references(rp)
    annexes(rp, res)
    config.RAPPORT.mkdir(exist_ok=True)
    chemin = config.RAPPORT / f"ProjetC3_{config.NOM1}_{config.NOM2}_rapport.docx"
    rp.sauver(chemin)
    n_trous = sum(p.text.count(A_COMPLETER) + p.text.count("[À compléter]") for p in rp.doc.paragraphs)
    n_trous += sum(c.text.count(A_COMPLETER) for t in rp.doc.tables for row in t.rows for c in row.cells)
    print(f"Rapport écrit : {chemin}  ({rp.n_fig} figures, {rp.n_tab} tableaux, "
          f"{n_trous} repères « à compléter » restants)")
    if pdf:
        p = mettre_a_jour_et_pdf(chemin)
        if p:
            print("PDF écrit :", p)
    return chemin


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-pdf", action="store_true")
    generer(pdf=not ap.parse_args().sans_pdf)
