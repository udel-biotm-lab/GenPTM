#!/bin/bash
set -e  # stop if any script fails

echo "Running pipeline..."

python3 1_sent_annot.py
python3 2_conj_modified.py
python3 3_is_a_extractor.py
python3 4_rules_modify.py
python3 5_associated_prot.py
python3 6_protein_propagate.py
python3 before_7_1.py
python3 before_7_2.py
python3 before_7_3.py
python3 7_is_a_propagation_modified.py
python3 8_conj_prop.py
python3 9_final_output.py
python3 10_detected_from_other_sent.py
python3 11_associate_protein.py
python3 12_mod_of_P.py
python3 13_mod_prop.py

echo "Pipeline finished!"
