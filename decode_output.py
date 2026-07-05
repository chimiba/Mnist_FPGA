# ============================================================
# decode_output.py - lit sim_output.txt et donne la prediction
#
# sim_output.txt : 10 lignes binaires = SM_PROB_0 ... SM_PROB_9
# La prediction = la classe avec la plus grande probabilite.
#
# Usage : python decode_output.py
# ============================================================
from flopoco import flopoco_to_float

probas = []
for ligne in open("sim_output.txt"):
    ligne = ligne.strip()
    if ligne:
        probas.append(flopoco_to_float(int(ligne, 2)))

somme = sum(probas)
print("classe : valeur        : pourcentage")
for k, p in enumerate(probas):
    pct = 100 * p / somme if somme else 0
    fleche = "  <--" if p == max(probas) else ""
    print("  %d    : %.4e : %6.2f%%%s" % (k, p, pct, fleche))

pred = probas.index(max(probas))
print("\nPREDICTION = %d" % pred)
