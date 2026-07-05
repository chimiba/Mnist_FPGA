# ============================================================
# gen_tb.py - genere le testbench VHDL pour Mon_RTL
#
# Principe : les entrees (image + poids) sont cablees en CONSTANTES.
# Comme elles ne changent pas, il suffit d'attendre assez de cycles
# (LATENCE) pour que le pipeline se remplisse, puis de lire les
# 10 sorties SM_PROB_* et de les ecrire dans sim_output.txt.
#
# Usage : python gen_tb.py
#   (lit Mon_RTL.vhdl, weights_flopoco.txt, image_flopoco.txt)
# ============================================================
import re
from flopoco import WIDTH, to_bin

FICHIER_RTL = "Mon_RTL.vhdl"
LATENCE = 300            # nb de cycles a attendre avant de lire

# ---- 1) lire les ports de l'entite Mon_RTL ----
texte = open(FICHIER_RTL).read()
entrees = re.findall(r'(\w+)\s*:\s*in\s+std_logic_vector', texte)
sorties = re.findall(r'(\w+)\s*:\s*out\s+std_logic_vector', texte)
entrees = [p for p in entrees if p != "clk"]

# ---- 2) lire les valeurs (poids + image) ----
valeurs = {}
for fichier in ["weights_flopoco.txt", "image_flopoco.txt"]:
    for ligne in open(fichier):
        nom, hexval = ligne.split()
        valeurs[nom] = int(hexval, 16)

manquants = [p for p in entrees if p not in valeurs]
if manquants:
    print("ERREUR : %d entrees sans valeur, ex: %s" % (len(manquants), manquants[:5]))
    exit(1)

# ---- 3) ecrire le testbench ----
tb = []
tb.append("library ieee;")
tb.append("use ieee.std_logic_1164.all;")
tb.append("use std.textio.all;")
tb.append("")
tb.append("entity tb_Mon_RTL is")
tb.append("end entity;")
tb.append("")
tb.append("architecture sim of tb_Mon_RTL is")
tb.append("  signal clk : std_logic := '0';")
tb.append("  signal fini : boolean := false;")
for p in entrees:      # entrees = constantes binaires
    tb.append('  signal %s : std_logic_vector(%d downto 0) := "%s";'
              % (p, WIDTH - 1, to_bin(valeurs[p])))
for p in sorties:
    tb.append("  signal %s : std_logic_vector(%d downto 0);" % (p, WIDTH - 1))
tb.append("begin")
tb.append("")
tb.append("  -- instance du circuit a tester")
tb.append("  dut : entity work.Mon_RTL")
tb.append("  port map (")
tb.append("    clk => clk,")
tb.append(",\n".join("    %s => %s" % (p, p) for p in entrees + sorties))
tb.append("  );")
tb.append("")
tb.append("  -- horloge 50 MHz (periode 20 ns)")
tb.append("  process begin")
tb.append("    while not fini loop")
tb.append("      clk <= '0'; wait for 10 ns;")
tb.append("      clk <= '1'; wait for 10 ns;")
tb.append("    end loop;")
tb.append("    wait;")
tb.append("  end process;")
tb.append("")
tb.append("  -- attendre puis ecrire les sorties dans un fichier")
tb.append("  process")
tb.append("    file f : text;")
tb.append("    variable l : line;")
tb.append("  begin")
tb.append("    for i in 1 to %d loop" % LATENCE)
tb.append("      wait until rising_edge(clk);")
tb.append("    end loop;")
tb.append('    file_open(f, "sim_output.txt", write_mode);')
for p in sorties:
    tb.append("    write(l, to_string(%s)); writeline(f, l);" % p)
tb.append("    file_close(f);")
tb.append('    report "fini : sorties dans sim_output.txt";')
tb.append("    fini <= true;")
tb.append("    wait;")
tb.append("  end process;")
tb.append("")
tb.append("end architecture;")

open("tb_Mon_RTL.vhd", "w").write("\n".join(tb) + "\n")
print("tb_Mon_RTL.vhd genere (%d entrees, %d sorties, latence %d cycles)"
      % (len(entrees), len(sorties), LATENCE))
