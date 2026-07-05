# ============================================================
# image_to_flopoco.py - convertit une image en 784 entrees FloPoCo
#
# L'image est mise en niveaux de gris, redimensionnee en 28x28,
# et chaque pixel est ramene dans [0,1] (comme a l'entrainement).
# Ordre : ligne par ligne -> X_0 ... X_783
#
# MNIST = chiffre BLANC sur fond NOIR. Pour une photo classique
# (chiffre sombre sur fond clair), ajouter --invert.
#
# Usage : python image_to_flopoco.py mon_image.png [--invert]
# ============================================================
import sys
from PIL import Image
from flopoco import float_to_flopoco, to_hex

if len(sys.argv) < 2:
    print("usage : python image_to_flopoco.py image.png [--invert]")
    sys.exit(1)

chemin = sys.argv[1]
invert = "--invert" in sys.argv

img = Image.open(chemin).convert("L").resize((28, 28))
pixels = list(img.getdata())            # 784 valeurs 0..255

with open("image_flopoco.txt", "w") as f:
    for j, p in enumerate(pixels):
        val = p / 255.0
        if invert:
            val = 1.0 - val
        f.write("X_%d  %s\n" % (j, to_hex(float_to_flopoco(val))))

print("784 pixels ecrits dans image_flopoco.txt")
