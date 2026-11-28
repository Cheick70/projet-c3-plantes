"""Fonctions utilitaires : graine, matériel, sauvegarde JSON, journal des expériences."""
import json
import random
import platform
from datetime import datetime
from pathlib import Path

import numpy as np

from . import config


def fixer_graine(graine: int = config.GRAINE) -> None:
    """Rend les expériences reproductibles (Python, NumPy, PyTorch)."""
    random.seed(graine)
    np.random.seed(graine)
    try:
        import torch
        torch.manual_seed(graine)
        torch.cuda.manual_seed_all(graine)
    except ImportError:
        pass


def appareil():
    import torch
    if torch.cuda.is_available():
        return torch.device("cuda")
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def description_materiel() -> dict:
    """Matériel et versions, reportés dans le rapport (section 3 – Méthodes)."""
    info = {"python": platform.python_version(), "systeme": platform.platform()}
    try:
        import torch, torchvision
        info["torch"] = torch.__version__
        info["torchvision"] = torchvision.__version__
        info["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "aucun (CPU)"
    except ImportError:
        pass
    info["cpu"] = platform.processor() or platform.machine()
    return info


def sauver_json(obj, chemin: Path) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def lire_json(chemin: Path, defaut=None):
    chemin = Path(chemin)
    if not chemin.exists():
        return defaut
    return json.loads(chemin.read_text(encoding="utf-8"))


def journaliser_experience(ligne: dict) -> None:
    """Ajoute une ligne au tableau de toutes les expériences (results/experiences.csv)."""
    import pandas as pd
    chemin = config.RESULTATS / "experiences.csv"
    ligne = {"date": datetime.now().strftime("%Y-%m-%d %H:%M"), **ligne}
    df = pd.read_csv(chemin) if chemin.exists() else pd.DataFrame()
    df = pd.concat([df, pd.DataFrame([ligne])], ignore_index=True)
    df.to_csv(chemin, index=False)
