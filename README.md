# MNIST sur FPGA — Inférence d'un réseau de neurones en VHDL (FloPoCo) vs HLS

Implémentation matérielle complète de l'inférence d'un MLP **784-4-10** entraîné sur
MNIST, ciblant une **ZedBoard (Zynq XC7Z020)**, avec deux flots comparés :

- **Flot custom** : code C → **LLM** → graphe de flot de données **JSON** → générateur
  **Python** → **VHDL**, opérateurs flottants générés par **FloPoCo** en précision
  personnalisée (16 bits).
- **Flot HLS** : même réseau écrit en C++ et synthétisé avec **Vitis HLS** (float 32 bits).

> Projet réalisé dans le cadre d'un Master 1 Systèmes Embarqués.

---

## 1. Flux de conception (C → LLM → JSON → Python → VHDL)

L'originalité du flot custom est la génération **entièrement automatique** du RTL à
partir d'une description algorithmique :

```mermaid
flowchart LR
    A["Code C"] -->|LLM| B["JSON"] --> C["Générateur<br/>Python"] --> F["VHDL"]
    D["FloPoCo"] -->|opérateurs<br/>+ latences| C

    style A fill:#e1f5fe
    style B fill:#fff9c4
    style F fill:#c8e6c9
```

Le passage par un JSON intermédiaire découple la description de l'algorithme de la
génération matérielle : changer de réseau (taille, couches) ne demande que de
régénérer le JSON, jamais d'écrire du VHDL à la main.

---

## 2. Architecture du réseau

```
Image 28x28 (784 pixels, [0,1])
        │
   Linear 784 → 4          (3136 poids + 4 biais)
        │
      ReLU                  (comparateur + multiplexeur en matériel)
        │
   Linear 4 → 10            (40 poids + 10 biais)
        │
     Softmax                (10× exp, somme, 10× division)
        │
   SM_PROB_0 .. SM_PROB_9   (probabilités par classe)
```

**Format flottant personnalisé (FloPoCo, 16 bits)** :
`[exception(2) | signe(1) | exposant(5) | mantisse(10)]` → mots de 18 bits au total
(les 2 bits d'exception encodent zéro / normal / infini / NaN).
Le réglage `wE/wF` est centralisé dans `flopoco.py` et se propage à toute la chaîne
(poids, image, testbench, décodage).

---

## 3. Chaîne de vérification

La validation repose sur trois calculs indépendants sur les **mêmes** poids et la
**même** image :

| Calcul | Outil | Rôle |
|---|---|---|
| RTL (simulation) | GHDL + `decode_output.py` | le circuit réel |
| Référence float | `predict_python.py` | l'oracle logiciel |
| Modèle entraîné | PyTorch | la précision atteignable |

Résultat : **prédictions identiques RTL / Python** (ex. classe 7, ~98 % de confiance
sur `mnist_7_0.png`).

---

## 4. Structure du dépôt

```
Mnist_FPGA/
├── flopoco.py            # conversion float <-> FloPoCo (RÉGLAGE wE/wF ICI)
├── rtlGEN.py             # JSON -> VHDL + génération des opérateurs FloPoCo
├── export_mnist.py       # export d'images MNIST 28x28 en PNG
├── image_to_flopoco.py   # image -> 784 entrées au format FloPoCo
├── gen_tb.py             # génération du testbench VHDL
├── decode_output.py      # décodage de la sortie de simulation
├── predict_python.py     # référence logicielle
├── script.tcl            # synthèse Vivado (estimation ressources)
├── Prompt/               # prompts LLM utilisés pour générer le JSON
├── VHDL/                 # opérateurs FloPoCo 5_10 + Mon_RTL.vhdl générés
├── hls/
│   └── mnist.cpp         # même réseau en C++ pour Vitis HLS
└── mnist_png/            # 10 images de test (une par chiffre)
```

---

## 5. Utilisation

### Prérequis
```bash
pip install torch torchvision pillow numpy
sudo apt install ghdl                # simulateur VHDL
# FloPoCo compilé (https://flopoco.org), chemin réglé dans rtlGEN.py
# Vivado / Vitis HLS 2022.2 pour la synthèse
```

### Pipeline complet
```bash
python rtlGEN.py                                  # JSON -> Mon_RTL.vhdl + opérateurs
python export_mnist.py
python image_to_flopoco.py mnist_png/mnist_7_0.png
python gen_tb.py
ghdl -a --std=08 -fsynopsys VHDL/*.vhdl tb_Mon_RTL.vhd
ghdl -e --std=08 -fsynopsys tb_Mon_RTL
ghdl -r --std=08 -fsynopsys tb_Mon_RTL
python decode_output.py                           # prédiction du matériel
python predict_python.py                          # référence : même classe attendue
vivado -mode batch -source script.tcl             # estimation ressources
```

---

## 6. Résultats de synthèse (XC7Z020 — 53 200 LUT, 106 400 FF, 220 DSP)

Architecture **entièrement déroulée** (un opérateur matériel par opération du réseau)
contre architecture **repliée** produite par HLS (opérateurs partagés dans le temps) :

| Flot | Précision | LUT | FF | DSP |
|---|---|---|---|---|
| FloPoCo déroulé | 16 bits (wE=5, wF=10) | 1 021 408 (**1920 %**) | 117 770 | 0 |
| HLS sans unroll | float 32 bits | 5 532 (**10 %**) | 3 720 | 14 (**6 %**) |
| HLS unroll complet | float 32 bits | 2 412 600 (**4535 %**) | 1 547 393 | 15 970 (**7259 %**) |

*Remarque : en déroulant toutes les boucles, HLS explose encore plus que le
flot FloPoCo (float 32 bits vs 16 bits, et opérateurs moins optimisés que
ceux de FloPoCo). Les deux flots déroulés dépassent la cible de plus d'un
ordre de grandeur : seule l'architecture repliée est viable.*

### Analyse

- **Le design FloPoCo déroulé n'est PAS implémentable** : 1920 % des LUT, et
  ~72 000 broches d'entrée (image + poids en ports) pour ~200 disponibles.
  La synthèse n'est possible qu'en mode *out-of-context* (estimation) —
  aucun bitstream ne peut être généré pour la ZedBoard.
- En 16 bits les multiplications tiennent en LUT (0 DSP) mais les LUT débordent
  quand même (1920 %).
- **HLS (sans unroll) tient dans 10 % du FPGA** au prix d'une latence ~200× plus grande : il
  réutilise quelques MAC séquentiellement au lieu de dupliquer le silicium.
- L'écart n'est **pas dû à l'outil mais à l'architecture** (parallélisme spatial
  vs temporel). Le compromis surface ↔ temps est le résultat central du projet.

---

## 7. Problème : ressources insuffisantes

Le design déroulé **n'est pas implémentable** sur la ZedBoard : il demande
1920 % des LUT disponibles, et expose l'image et les poids en ports d'entrée
(~72 000 broches pour ~200 disponibles). La synthèse n'est possible qu'en mode
*out-of-context* (estimation) — aucun bitstream ne peut être généré.

Le nombre d'opérateurs croît linéairement avec le nombre de poids
(≈ 2 opérateurs par poids : 1 multiplieur + 1 additionneur) :

| Réseau | Poids | Opérateurs | Faisabilité en déroulé |
|---|---|---|---|
| 784-4-10 (ce projet) | ~3 190 | 6 389 | 1920 % du XC7Z020 (estimation seule) |
| 784-25-10 | ~19 900 | ~40 000 | très au-delà de la cible |
| 784-1000-10 | ~795 000 | ~1,6 M | fichier VHDL > 1,3 Go, impraticable |

Le flot déroulé n'est donc viable que pour de très petits réseaux ; au-delà,
une architecture **repliée** est indispensable.

Collisions de noms FloPoCo : des opérateurs générés séparément peuvent définir des sous-entités homonymes (MultTable_uid...) de tailles différentes ; l'analyse GHDL échoue si les fichiers sont mélangés dans la même librairie.
Synthèse top-level impossible : le design expose image et poids en ports (~72 000 broches pour ~200 disponibles) → synthèse uniquement en mode out-of-context (estimation des ressources, pas d'implémentation réelle).


## 8. Perspectives

Découper le réseau en **modules AXI-Stream** (un par couche), générés
automatiquement depuis le JSON :

```mermaid
flowchart LR
    I["Image"] -->|AXIS| FC1["FC1"] -->|AXIS| RELU["ReLU"] -->|AXIS| FC2["FC2"] -->|AXIS| SM["Softmax"] -->|AXIS| O["Probabilités"]

    style I fill:#e1f5fe
    style O fill:#c8e6c9
```

Chaque module aurait sa FSM, ses poids en ROM et quelques opérateurs FloPoCo
réutilisés (architecture repliée). Avantages : blocs testables séparément,
plus de ports de poids, ressources indépendantes de la taille du réseau, et
intégration directe dans un block design Vivado (DMA + ARM du Zynq) — donc
une implémentation **réellement possible** sur ZedBoard.

## 9. Outils

| Outil | Rôle | Version |
|---|---|---|
| [FloPoCo](https://flopoco.org) | opérateurs flottants VHDL sur mesure | target Zynq7000, 50 MHz |
| [GHDL](https://ghdl.github.io/ghdl/) | simulation VHDL (VHDL-2008, `-fsynopsys`) | — |
| Vivado | synthèse, estimation ressources | 2022.2 |
| Vitis HLS | synthèse haut niveau C++ | 2022.2 |
| PyTorch | entraînement du MLP | — |
| LLM | extraction du graphe de calcul C → JSON | — |
