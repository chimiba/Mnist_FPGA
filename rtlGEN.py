import json
import subprocess
import re
import os

# ==========================================
# CONFIGURATION
# ==========================================
JSON_FILE = "Mon_RTL.json"
FLOPOCO_BIN = "/home/chimi/flopoco/build/bin/flopoco"
TIMING_REPORT_FILE = "timings_report.txt"

CLOCK_PERIOD = 20.0  # ns (pour une fréquence de 50 MHz)
BASIC_GATE_DELAY = 5.0  # ns (délai arbitraire pour la logique simple comme les MUX)
TIMING_MARGIN = 4.0 
mapping = {
    "ADD":  "FPAdd",
    "SUB":  "FPSub",
    "MULT": "FPMult",
    "CMP":  "FPComparator",
    "DIV":  "FPDiv",
    "SQRT": "FPSqrt",
    "EXP" : "FPExp",
    "CONV": "FPConv",
}

# ==========================================
# FONCTIONS UTILITAIRES
# ==========================================
def parse_flopoco_timing(filepath):
    """Extrait la latence (cycles) et le timing (ns) uniquement du composant principal."""
    latency = 0
    delay_ns = 0.0
    
    if not os.path.exists(filepath):
        return latency, delay_ns

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
        # FloPoCo sépare ses entités par des lignes de tirets.
        # On découpe le texte dès qu'il y a 50 tirets ou plus.
        blocks = re.split(r'-{50,}', content)
        
        # Le composant principal est le dernier bloc contenant des timings
        main_block = ""
        for block in reversed(blocks):
            if "approx. output signal timings" in block:
                main_block = block
                break
                
        # Sécurité au cas où la structure serait différente
        if not main_block:
            main_block = content 
            
        # 1. Extraction de la latence UNIQUEMENT dans ce bloc final
        m_lat = re.search(r"--\s*Pipeline depth:\s*(\d+)", main_block, re.IGNORECASE)
        if m_lat:
            latency = int(m_lat.group(1))
        elif re.search(r"--\s*combinatorial", main_block, re.IGNORECASE):
            latency = 0
            
        # 2. Extraction du timing UNIQUEMENT dans ce bloc final
        m_times = re.findall(r"approx\. output signal timings.*?c\d+,\s*([\d.]+)ns", main_block, re.IGNORECASE)
        if m_times:
            delay_ns = max(float(t) for t in m_times)
            
    return latency, delay_ns

def components_name(op_type, wE, wF):
    if op_type == "ADD": return f"FPAdd_{wE}_{wF}_Freq50_uid2"
    if op_type == "MULT": return f"FPMult_{wE}_{wF}_uid2_Freq50_uid3"
    if op_type == "CMP": return f"FPComparator_{wE}_{wF}_Freq50_uid2"
    if op_type == "SUB": return f"FPSub_{wE}_{wF}_Freq50_uid2"
    if op_type == "DIV": return f"FPDiv_{wE}_{wF}_Freq50_uid2"
    if op_type =="SQRT": return f"FPSqrt_{wE}_{wF};"
    if op_type =="EXP": return f"FPExp_{wE}_{wF}_Freq50_uid2"

def components_name_conv(wEIn, wFIn, wEOut, wFOut):
    return f"FPConv_{wEIn}_{wFIn}_to_{wEOut}_{wFOut}_Freq50_uid2"

# ==========================================
# LECTURE DES DONNEES
# ==========================================
with open(JSON_FILE, "r") as f:
    data = json.load(f)

# ==========================================
# NOM D'ENTITE / FICHIER DE SORTIE DYNAMIQUE
# ==========================================
# Au lieu de figer "Mon_RTL" en dur, on dérive le nom de l'entité
# (et donc du fichier .vhdl généré) à partir du module_name du JSON.
# Permet de générer fc1.vhdl, fc2.vhdl, softmax.vhdl, etc. en changeant
# uniquement JSON_FILE, sans collision de nom d'entité entre les modules.
entity_name = data.get("module_name", "Mon_RTL")
output_vhdl_file = f"{entity_name}.vhdl"

done = set()

# ==========================================
# ETAPE 1 : GENERATION FLOPOCO ET EXTRACTION
# ==========================================
print("========== Generation flopoco ==========")

with open(TIMING_REPORT_FILE, "w") as f_report:
    f_report.write("Rapport de Latence et Timing FloPoCo (Zynq7000 @ 50MHz)\n")
    f_report.write("=========================================================\n\n")

    for op in data["operators"]:
        op_type = op["type"]
        if op_type not in mapping:
            continue

        operator = mapping[op_type]

        if op_type == "CONV":
            wEIn, wFIn = op["weIn"], op["wfIn"]
            wEOut, wFOut = op["weOut"], op["wfOut"]
            op_key = f"CONV_{wEIn}_{wFIn}_{wEOut}_{wFOut}"
            output_file = f"FPConv_{wEIn}_{wFIn}_{wEOut}_{wFOut}.vhdl"
            cmnd = [
                FLOPOCO_BIN, "target=Zynq7000", "frequency=50", operator,
                f"weIn={wEIn}", f"wfIn={wFIn}", f"weOut={wEOut}", f"wfOut={wFOut}",
                f"outputFile={output_file}"
            ]
        else:
            wE, wF = op["we"], op["wf"]
            op_key = f"{op_type}_{wE}_{wF}"
            
            if operator == "FPSub":
                output_file = f"FPSub_{wE}_{wF}.vhdl"
                cmnd = [
                    FLOPOCO_BIN, "target=Zynq7000", "frequency=50", "FPAdd",
                    f"wE={wE}", f"wf={wF}", "sub=True", f"outputFile={output_file}"
                ]
            else:
                output_file = f"{operator}_{wE}_{wF}.vhdl"
                cmnd = [
                    FLOPOCO_BIN, "target=Zynq7000", "frequency=50", operator,
                    f"wE={wE}", f"wF={wF}", f"outputFile={output_file}"
                ]

        if op_key not in done:
            print("La commande a faire:", " ".join(cmnd))
            try:
                subprocess.run(cmnd, check=True, capture_output=True, text=True)
                print(f"{op_key} genere")
                
                # Parsing dynamique corrigé
                lat_cycles, delay_ns = parse_flopoco_timing(output_file)
                f_report.write(f"Operateur : {op_key:<20} | Fichier : {output_file:<25} | Latence : {lat_cycles:<2} cycles | Timing max : {delay_ns:>6} ns\n")
                
                op["lat_cycles"] = lat_cycles
                op["delay_ns"] = delay_ns

            except subprocess.CalledProcessError as e:
                print(f"Erreur pour {op_key}:")
                print(e.stderr)
                f_report.write(f"Operateur : {op_key:<20} | ERREUR DE GENERATION\n")
                op["lat_cycles"], op["delay_ns"] = 0, 0.0
                
            done.add(op_key)
        else:
            output_file = [arg.split("=")[1] for arg in cmnd if arg.startswith("outputFile=")][0]
            op["lat_cycles"], op["delay_ns"] = parse_flopoco_timing(output_file)

print(f"\n========== Generation FLOPOCO terminee (Rapport ecrit dans {TIMING_REPORT_FILE}) ========== \n")


# ==========================================
# ETAPE 2 : ALGORITHME DE SYNCHRONISATION
# ==========================================
arrival_cycles = {}
arrival_times_ns = {}
signal_widths = {}
required_delays = {}

# ==========================================
# EXTRACTION ROBUSTE DES ENTREES / SORTIES
# ==========================================
if "signals" in data:
    # Structure classique (sous-module ou fpga_datapath_full.json complet)
    inputs = data["signals"]["inputs"]
    outputs = data["signals"]["outputs"]
elif "global_inputs" in data:
    # Structure alternative (type top_level.json)
    inputs = data["global_inputs"]
    outputs = data["global_outputs"]
else:
    raise KeyError("CRITIQUE : Impossible de trouver les entrées/sorties. Le JSON doit contenir soit une clé 'signals', soit 'global_inputs'.")

for i in inputs:
    arrival_cycles[i['name']] = 0
    arrival_times_ns[i['name']] = 0.0
    signal_widths[i['name']] = i['width']

for op in data["operators"]:
    op_type = op["type"]
    w = op.get("width", 34)

    if op_type in ["CMP", "OR", "AND", "XOR", "NOT"]:
        for out in op["outputs"]:
            signal_widths[out] = 1
    elif op_type == "MUX":
        sig_in = op["inputs"][1]["signal"]
        signal_widths[op["outputs"][0]] = signal_widths.get(sig_in, 34)
        if "width" in op:
            signal_widths[op["outputs"][0]] = op["width"]
    else:
        for out in op["outputs"]:
            signal_widths[out] = w

for op in data["operators"]:
    max_c = 0
    for inp in op["inputs"]:
        sig = inp["signal"]
        c = arrival_cycles.get(sig, 0)
        if c > max_c:
            max_c = c
            
    max_t = 0.0
    for inp in op["inputs"]:
        sig = inp["signal"]
        c = arrival_cycles.get(sig, 0)
        t = arrival_times_ns.get(sig, 0.0)
        if c == max_c and t > max_t:
            max_t = t

    op_lat = op.get("lat_cycles", 0)
    op_delay = op.get("delay_ns", BASIC_GATE_DELAY)

    # Analyse du WNS et cassure du chemin critique
    total_combinatorial = max_t + op_delay + 0.5 
    
    if total_combinatorial > (CLOCK_PERIOD - TIMING_MARGIN):

        max_c += 1
        max_t = 0.0 
    
    delayed_inputs = []
    for inp in op["inputs"]:
        sig = inp["signal"]
        c = arrival_cycles.get(sig, 0)
        delay_cycles = max_c - c
        
        if delay_cycles > 0:
            if sig not in required_delays or delay_cycles > required_delays[sig]:
                required_delays[sig] = delay_cycles
            delayed_inputs.append(f"{sig}_d{delay_cycles}")
        else:
            delayed_inputs.append(sig)

    op["delayed_inputs"] = delayed_inputs

    if op_lat == 0:
        out_c = max_c
        out_t = max_t + op_delay
    else:
        out_c = max_c + op_lat
        out_t = op_delay 

    for out in op["outputs"]:
        arrival_cycles[out] = out_c
        arrival_times_ns[out] = out_t


# ==========================================
# ETAPE 3 : GENERATION VHDL
# ==========================================
vhdl= []
vhdl.append("library IEEE;")
vhdl.append("use IEEE.STD_LOGIC_1164.ALL;\n")

vhdl.append(f"entity {entity_name} is")
vhdl.append("port (")
vhdl.append("  clk : in std_logic;")

for i in inputs:
    vhdl.append(f"  {i['name']} : in std_logic_vector({i['width']-1} downto 0);")

for i,o in enumerate(outputs):
    sep = ";" if i < len(outputs) - 1 else ""
    out_width = data.get("width", 34) - 1
    vhdl.append(f"  {o} : out std_logic_vector({out_width} downto 0){sep}")

vhdl.append(");")
vhdl.append(f"end {entity_name};\n")
vhdl.append(f"architecture behavior of {entity_name} is \n")

internal_flopoco = set()
internal_mux = set()

for op in data["operators"]:
    if op["type"] == "CMP":
        for out in op["outputs"]:
            if out not in outputs:
                internal_mux.add(out)
    elif op["type"] in ["OR", "XOR", "AND"]:
        for out in op["outputs"]:
            if out not in outputs:
                internal_flopoco.add(out)
    else:
        for out in op["outputs"]:
            if out not in outputs:
                internal_flopoco.add(out)

vhdl.append("  -- Signaux internes (FloPoCo)")
# OPTIMISATION : consultation directe du dictionnaire signal_widths (O(1))
# au lieu de reparcourir data["operators"] pour chaque signal (O(n) -> O(n^2) au total).
# signal_widths est déjà rempli plus haut pour chaque sortie d'opérateur.
for s in sorted(internal_flopoco):
    w = signal_widths.get(s, 34)
    if w == 1:
        vhdl.append(f"  signal {s} : std_logic;")
    else:
        vhdl.append(f"  signal {s} : std_logic_vector({w-1} downto 0);")

vhdl.append("\n  -- Signaux Logique Simple")
for s in sorted(internal_mux):
    vhdl.append(f"  signal {s} : std_logic;")

if required_delays:
    vhdl.append("\n  -- Signaux de synchronisation (Pipelines d'alignement)")
    for sig in sorted(required_delays.keys()):
        max_d = required_delays[sig]
        w = signal_widths.get(sig, 34)
        for d in range(1, max_d + 1):
            if w == 1:
                vhdl.append(f"  signal {sig}_d{d} : std_logic;")
            else:
                vhdl.append(f"  signal {sig}_d{d} : std_logic_vector({w-1} downto 0);")

vhdl.append("\nbegin\n")

if required_delays:
    vhdl.append("  -- ==========================================")
    vhdl.append("  -- PROCESSUS DE SYNCHRONISATION")
    vhdl.append("  -- ==========================================")
    vhdl.append("  process(clk)")
    vhdl.append("  begin")
    vhdl.append("    if rising_edge(clk) then")
    for sig in sorted(required_delays.keys()):
        max_d = required_delays[sig]
        vhdl.append(f"      {sig}_d1 <= {sig};")
        for d in range(2, max_d + 1):
            vhdl.append(f"      {sig}_d{d} <= {sig}_d{d-1};")
    vhdl.append("    end if;")
    vhdl.append("  end process;\n")
    vhdl.append("  -- ==========================================\n")

for idx, op in enumerate(data["operators"]):
    op_type = op["type"]
    outs    = op["outputs"]
    d_inpts = op["delayed_inputs"]
    inst    = f"op_{idx}"

    if op_type == "CONV":
        wEIn, wFIn = op["weIn"], op["wfIn"]
        wEOut, wFOut = op["weOut"], op["wfOut"]
    else:
        wF = op.get("wf", 23)
        wE = op.get("we", 8)

    if op_type in ["ADD", "MULT", "SUB", "DIV"]:
        vhdl.append(f"  {inst}: entity work.{components_name(op_type,wE , wF)}")
        vhdl.append("    port map(")
        vhdl.append(f"      clk => clk,")
        vhdl.append(f"      X => {d_inpts[0]},")
        vhdl.append(f"      Y => {d_inpts[1]},")
        vhdl.append(f"      R => {outs[0]}")
        vhdl.append("    );\n")

    elif op_type in ["SQRT", "EXP"]:
        vhdl.append(f"  {inst}: entity work.{components_name(op_type,wE , wF)}")
        vhdl.append("    port map(")
        vhdl.append(f"      clk => clk,")
        vhdl.append(f"      X => {d_inpts[0]},")
        vhdl.append(f"      R => {outs[0]}")
        vhdl.append("    );\n")

    elif op_type == "CONV":
        vhdl.append(f"  {inst}: entity work.{components_name_conv(wEIn, wFIn, wEOut, wFOut)}")
        vhdl.append("    port map(")
        vhdl.append(f"      clk => clk,")
        vhdl.append(f"      X => {d_inpts[0]},")
        vhdl.append(f"      R => {outs[0]}")
        vhdl.append("    );\n")

    elif op_type == "CMP":
        vhdl.append(f"  {inst}: entity work.{components_name(op_type, wE , wF)}")
        vhdl.append("    port map(")
        vhdl.append(f"      clk       => clk,")
        vhdl.append(f"      X         => {d_inpts[0]},")
        vhdl.append(f"      Y         => {d_inpts[1]},")
        vhdl.append(f"      unordered => {outs[0]},")
        vhdl.append(f"      XltY      => {outs[1]},")
        vhdl.append(f"      XeqY      => {outs[2]},")
        vhdl.append(f"      XgtY      => {outs[3]},")
        vhdl.append(f"      XleY      => {outs[4]},")
        vhdl.append(f"      XgeY      => {outs[5]}")
        vhdl.append("    );\n")
        
    elif op_type == "MUX":
        vhdl.append(f"  {outs[0]} <= {d_inpts[1]} when {d_inpts[0]} = '1' else {d_inpts[2]};\n")

    elif op_type == "OR":
        vhdl.append(f"  {outs[0]} <= {d_inpts[0]} or {d_inpts[1]};\n")

    elif op_type == "AND":
        vhdl.append(f"  {outs[0]} <= {d_inpts[0]} and {d_inpts[1]};\n")

    elif op_type == "XOR":
        vhdl.append(f"  {outs[0]} <= {d_inpts[0]} xor {d_inpts[1]};\n")

    elif op_type == "NOT":
        vhdl.append(f"  {outs[0]} <= not {d_inpts[0]};\n")

vhdl.append("end behavior;")

with open(output_vhdl_file, "w") as f:
    f.write("\n".join(vhdl))

print(f"VHDL genere avec succes : {output_vhdl_file}")