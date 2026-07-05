set PART xc7z020clg484-1

# 1 seul thread = moins de pics mémoire (un peu plus lent, mais stable)
set_param general.maxThreads 1

# Projet en mémoire, pas sur disque -> pas de base de données projet, beaucoup plus léger
create_project -in_memory -part $PART

# Lecture des sources
read_vhdl -vhdl2008 [glob ./FP*_5_10.vhdl]
read_vhdl -vhdl2008 ./Mon_RTL.vhdl

# Synthèse
synth_design -top Mon_RTL -part $PART -mode out_of_context \
    -flatten_hierarchy none -directive RuntimeOptimized

# Rapports allégés
report_utilization -file rtl_utilization.rpt
report_timing -max_paths 1 -file rtl_timing.rpt