# ============================================================
# predict_python.py - calcule la prediction EN PYTHON (reference)
# a partir des memes fichiers weights_flopoco.txt et image_flopoco.txt.
#
# Sert a verifier le materiel : si le RTL et ce script donnent le
# meme chiffre, la simulation est correcte.
#
# Usage : python predict_python.py
# ============================================================
import math
from flopoco import flopoco_to_float

# ---- lire poids et image ----
val = {}
for fichier in ["weights_flopoco.txt", "image_flopoco.txt"]:
    for ligne in open(fichier):
        nom, hexval = ligne.split()
        val[nom] = flopoco_to_float(int(hexval, 16))

# ---- trouver H automatiquement ----
H = 0
while "L1_B_%d" % H in val:
    H += 1

# ---- couche 1 + ReLU ----
cache = []
for i in range(H):
    s = val["L1_B_%d" % i]
    for j in range(784):
        s += val["L1_W_%d_%d" % (i, j)] * val["X_%d" % j]
    cache.append(max(0.0, s))            # ReLU

# ---- couche 2 ----
logits = []
for k in range(10):
    s = val["L2_B_%d" % k]
    for m in range(H):
        s += val["L2_W_%d_%d" % (k, m)] * cache[m]
    logits.append(s)

# ---- softmax ----
exps = [math.exp(z) for z in logits]
somme = sum(exps)
probas = [e / somme for e in exps]

print("classe : probabilite")
for k, p in enumerate(probas):
    fleche = "  <--" if p == max(probas) else ""
    print("  %d    : %.6f%s" % (k, p, fleche))
print("\nPREDICTION Python = %d" % probas.index(max(probas)))
