#!/bin/bash
# Runs the Post-Processing stage of GenPTM (paper Section 3.3, Fig. 4).
#
# The BERT model only makes one decision at a time -- is this one marked
# protein or site actually modified? -- so this stage stitches those
# instance-level predictions back into whole, abstract-level answers:
# resolving pronouns and other references back to a real entity
# (coreference resolution), then figuring out which protein a given site
# actually belongs to (site-to-protein association).
#
# Input: the prediction spreadsheet written by
# Codes/BERT_Model/02_evaluate_model.py.
#
# As with the Instance Creation stage, several of these scripts still have
# hard-coded paths from the original author's machine. Check the CONFIG
# block near the top of each file in core_pipeline/ before running.
set -e

export GENPTM_DATA_DIR="${GENPTM_DATA_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../Datasets}"

cd "$(dirname "${BASH_SOURCE[0]}")/core_pipeline"

echo "[1/16]  Tagging sentences with [P]/[S] spans..."
python3 01_1_sent_annot.py

echo "[2/16]  Expanding conjunctively listed entities..."
python3 02_2_conj_modified.py

echo "[3/16]  Extracting is-a / apposition pairs..."
python3 03_3_is_a_extractor.py

echo "[4/16]  Applying site-to-protein grammar rules..."
python3 04_4_rules_modify.py

echo "[5/16]  Resolving remaining protein associations..."
python3 05_5_associated_prot.py

echo "[6/16]  Propagating associations to repeated site mentions..."
python3 06_6_protein_propagate.py

echo "[7/16]  Flagging nominalised-PTM sentences..."
python3 07_before_7_1.py

echo "[8/16]  Collecting group-level protein sets..."
python3 08_before_7_2.py

echo "[9/16]  Mapping unresolved sites to group proteins..."
python3 09_before_7_3.py

echo "[10/16] Running is-a / apposition propagation..."
python3 10_7_is_a_propagation_modified.py

echo "[11/16] Propagating across conjunctive lists..."
python3 11_8_conj_prop.py

echo "[12/16] Collapsing to abstract-level predictions..."
python3 12_9_final_output.py

echo "[13/16] Resolving cross-sentence references..."
python3 13_10_detected_from_other_sent.py

echo "[14/16] Merging cross-sentence associations..."
python3 14_11_associate_protein.py

echo "[15/16] Checking that the modification actually applies..."
python3 15_12_mod_of_P.py

echo "[16/16] Final fill-down of associated proteins..."
python3 16_13_mod_prop.py

echo
echo "Post-processing done. What's left is the abstract-level Protein /"
echo "Site / <Protein, Site> predictions reported in Table 2 of the paper."
