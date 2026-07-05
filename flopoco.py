# ============================================================
# flopoco.py - conversion float <-> format FloPoCo
#
# Format FloPoCo sur (2 + 1 + WE + WF) bits :
#   [exception(2) | signe(1) | exposant(WE) | mantisse(WF)]
#   exception : 00=zero  01=normal  10=infini  11=NaN
#
# >>> SEUL REGLAGE A CHANGER : WE et WF ci-dessous <<<
# ============================================================
import math

WE = 5      # bits d'exposant
WF = 10     # bits de mantisse

WIDTH = 2 + 1 + WE + WF          # largeur totale du mot
NB_HEX = (WIDTH + 3) // 4        # nb de caracteres hex


def float_to_flopoco(x):
    """Convertit un float Python en entier au format FloPoCo."""
    x = float(x)
    signe = 1 if math.copysign(1.0, x) < 0 else 0

    if x == 0.0:                       # cas zero
        return signe << (WE + WF)
    if math.isinf(x):                  # cas infini
        return (0b10 << (1 + WE + WF)) | (signe << (WE + WF))
    if math.isnan(x):                  # cas NaN
        return 0b11 << (1 + WE + WF)

    # decomposition |x| = 1.mantisse * 2^E
    m, e = math.frexp(abs(x))          # m dans [0.5,1[  ->  x = m*2^e
    E = e - 1
    mant = int(round((2 * m - 1) * (1 << WF)))   # partie fractionnaire sur WF bits
    if mant == (1 << WF):              # arrondi qui deborde -> renormaliser
        mant = 0
        E += 1

    biais = (1 << (WE - 1)) - 1
    exp = E + biais
    if exp < 0:                        # trop petit -> zero
        return signe << (WE + WF)
    if exp > (1 << WE) - 1:            # trop grand -> infini
        return (0b10 << (1 + WE + WF)) | (signe << (WE + WF))

    return (0b01 << (1 + WE + WF)) | (signe << (WE + WF)) | (exp << WF) | mant


def flopoco_to_float(v):
    """Convertit un entier FloPoCo en float Python."""
    exc = (v >> (1 + WE + WF)) & 0b11
    signe = (v >> (WE + WF)) & 1
    exp = (v >> WF) & ((1 << WE) - 1)
    mant = v & ((1 << WF) - 1)

    if exc == 0b00:
        return 0.0
    if exc == 0b10:
        return float('-inf') if signe else float('inf')
    if exc == 0b11:
        return float('nan')

    biais = (1 << (WE - 1)) - 1
    val = (1.0 + mant / (1 << WF)) * 2.0 ** (exp - biais)
    return -val if signe else val


def to_hex(v):
    """Entier -> chaine hexadecimale (largeur fixe)."""
    return format(v, '0%dX' % NB_HEX)


def to_bin(v):
    """Entier -> chaine binaire (largeur fixe)."""
    return format(v, '0%db' % WIDTH)


# petit test si on lance le fichier directement
if __name__ == '__main__':
    print("WE=%d WF=%d WIDTH=%d" % (WE, WF, WIDTH))
    for x in [0.0, 1.0, -1.0, 0.5, 3.14, 255.0]:
        v = float_to_flopoco(x)
        print("%8.3f -> %s -> %g" % (x, to_hex(v), flopoco_to_float(v)))
