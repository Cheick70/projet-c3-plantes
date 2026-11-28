"""Mesure du temps de réponse de l'application DÉPLOYÉE (section 6 du rapport).

    pip install gradio_client
    python -m src.mesurer_app --url https://<utilisateur>-diagnostic-plantes.hf.space --n 20

Envoie n fois une image d'exemple et mesure le temps aller-retour vu par l'utilisateur
(réseau + file d'attente + calcul). Le premier appel (réveil possible du Space) est mesuré à part.
"""
from __future__ import annotations

import argparse
import statistics
import time

from . import config
from .utils import sauver_json


def mesurer(url: str, n: int = 20, image: str | None = None) -> dict:
    from gradio_client import Client, handle_file
    image = image or str(next((config.APP / "exemples").glob("*.jpg"), None)
                         or next((config.APP / "exemples").glob("*.png")))
    t = time.perf_counter()
    client = Client(url)
    premier = client.predict(handle_file(image), api_name="/predict")
    t_premier = time.perf_counter() - t
    temps = []
    for _ in range(n):
        t = time.perf_counter()
        client.predict(handle_file(image), api_name="/predict")
        temps.append(time.perf_counter() - t)
    temps.sort()
    res = {"url": url, "n": n, "image": image.split("/")[-1],
           "premier_appel_s": round(t_premier, 2),
           "mediane_s": round(statistics.median(temps), 3),
           "moyenne_s": round(statistics.mean(temps), 3),
           "p95_s": round(temps[int(0.95 * (n - 1))], 3),
           "min_s": round(temps[0], 3), "max_s": round(temps[-1], 3),
           "exemple_sortie": str(premier[1])[:200]}
    sauver_json(res, config.RESULTATS / "temps_reponse_app.json")
    print(res)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=config.LIEN_APP)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--image")
    a = ap.parse_args()
    mesurer(a.url, a.n, a.image)
