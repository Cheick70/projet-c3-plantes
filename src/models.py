"""Architectures : CNN de référence conçu par l'équipe, ResNet18 et MobileNetV3 pré-entraînés."""
from __future__ import annotations

import torch
import torch.nn as nn
from torchvision import models


def bloc_conv(c_in: int, c_out: int) -> nn.Sequential:
    """Bloc Conv3x3-BN-ReLU x2 puis MaxPool 2x2 (motif VGG, vu aux TP02-TP03)."""
    return nn.Sequential(
        nn.Conv2d(c_in, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.Conv2d(c_out, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class CNNSimple(nn.Module):
    """CNN de référence : 4 blocs convolutifs (32-64-128-256 filtres), pooling global moyen,
    Dropout puis couche linéaire. Entrée 3 x 224 x 224 -> 256 x 14 x 14 -> 256 -> 38."""

    def __init__(self, nb_classes: int = 38, dropout: float = 0.4):
        super().__init__()
        self.features = nn.Sequential(bloc_conv(3, 32), bloc_conv(32, 64),
                                      bloc_conv(64, 128), bloc_conv(128, 256))
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(nn.Flatten(), nn.Dropout(dropout), nn.Linear(256, nb_classes))

    def forward(self, x):
        return self.classifier(self.pool(self.features(x)))


def construire_modele(nom: str, nb_classes: int = 38, pre_entraine: bool = True) -> nn.Module:
    """Fabrique les modèles. Pour le transfer learning, seule la dernière couche est remplacée."""
    if nom == "cnn_simple":
        return CNNSimple(nb_classes)
    if nom == "resnet18":
        poids = models.ResNet18_Weights.IMAGENET1K_V1 if pre_entraine else None
        m = models.resnet18(weights=poids)
        m.fc = nn.Linear(m.fc.in_features, nb_classes)
        return m
    if nom == "mobilenet_v3":
        poids = models.MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pre_entraine else None
        m = models.mobilenet_v3_large(weights=poids)
        m.classifier[3] = nn.Linear(m.classifier[3].in_features, nb_classes)
        return m
    raise ValueError(f"Modèle inconnu : {nom}")


def tete(modele: nn.Module, nom: str) -> nn.Module:
    """Couche de classification (seule partie entraînée pendant la phase « gelée »)."""
    if nom == "resnet18":
        return modele.fc
    if nom == "mobilenet_v3":
        return modele.classifier
    return modele.classifier


def geler_backbone(modele: nn.Module, nom: str, geler: bool = True) -> None:
    """Gèle (ou dégèle) tout le réseau sauf la tête de classification."""
    for p in modele.parameters():
        p.requires_grad = not geler
    for p in tete(modele, nom).parameters():
        p.requires_grad = True


def nb_parametres(modele: nn.Module) -> int:
    return sum(p.numel() for p in modele.parameters())


if __name__ == "__main__":
    for n in ("cnn_simple", "resnet18", "mobilenet_v3"):
        m = construire_modele(n, pre_entraine=False)
        y = m(torch.zeros(2, 3, 224, 224))
        print(f"{n:14s} sortie={tuple(y.shape)}  paramètres={nb_parametres(m):,}")
