"""Aide interne : ouvre le DOCX dans LibreOffice (sans interface), met à jour la table des matières
et les champs, réenregistre le DOCX puis exporte le PDF. Nécessite le module Python « uno »
(fourni avec LibreOffice ; présent sur Linux et Kaggle). Appelé par src/make_report.py.

    python src/_lo_update_toc.py rapport/ProjetC3_..._rapport.docx soffice
"""
import subprocess
import sys
import time
from pathlib import Path

import uno
from com.sun.star.beans import PropertyValue


def prop(nom, valeur):
    p = PropertyValue()
    p.Name, p.Value = nom, valeur
    return p


def main(docx: str, soffice: str = "soffice"):
    docx = Path(docx).resolve()
    port = 2002
    proc = subprocess.Popen([soffice, "--headless", "--invisible", "--norestore", "--nologo",
                             f"--accept=socket,host=localhost,port={port};urp;"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        ctx = None
        for _ in range(60):
            try:
                ctx = resolver.resolve(f"uno:socket,host=localhost,port={port};urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(0.5)
        if ctx is None:
            raise RuntimeError("Connexion à LibreOffice impossible")
        desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        doc = desktop.loadComponentFromURL(docx.as_uri(), "_blank", 0, (prop("Hidden", True),))
        # deux passes : la table des matières change la pagination
        for _ in range(2):
            idx = doc.getDocumentIndexes()
            for i in range(idx.getCount()):
                idx.getByIndex(i).update()
            doc.getTextFields().refresh()
        doc.storeToURL(docx.as_uri(), (prop("FilterName", "MS Word 2007 XML"),))
        doc.storeToURL(docx.with_suffix(".pdf").as_uri(),
                       (prop("FilterName", "writer_pdf_Export"),
                        prop("FilterData", uno.Any("[]com.sun.star.beans.PropertyValue", tuple([
                            prop("ExportBookmarks", True), prop("UseTaggedPDF", True)]))),))
        doc.close(True)
    finally:
        try:
            desktop.terminate()
        except Exception:
            pass
        time.sleep(1)
        proc.kill()


if __name__ == "__main__":
    main(*sys.argv[1:])
