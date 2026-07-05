# ============================================================
# export_mnist.py - sauvegarde des images MNIST 28x28 en PNG
# (deja au bon format : fond noir, chiffre blanc, pas de --invert)
# Le vrai chiffre est dans le nom du fichier : mnist_7_0.png = un 7.
#
# Usage : python export_mnist.py            -> un exemple de chaque chiffre
# ============================================================
import os
from torchvision import datasets

os.makedirs("mnist_png", exist_ok=True)
ds = datasets.MNIST("./data", train=False, download=True)

vus = set()
for img, label in ds:
    if label not in vus:
        nom = "mnist_png/mnist_%d_0.png" % label
        img.save(nom)
        print("ecrit", nom)
        vus.add(label)
    if len(vus) == 10:
        break
