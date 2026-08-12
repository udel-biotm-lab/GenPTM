#!/bin/bash
# Runs the Instance Creation stage of GenPTM (paper Section 3.2.1, Fig. 1):
# raw PubMed abstracts in, model-ready, Table-1-mapped sentences out.
#
# This just calls the 13 scripts in core_pipeline/ in the order they're
# meant to run. Every script reads its file paths from config.py --
# edit that file before your first run to point the pipeline at your
# own PMID list and data directory. See README.md for the full rundown
# of what each step expects and produces, and for what still needs a
# MongoDB lexicon (step 3) or a human review pass (between steps 11 and 12).
set -e

export GENPTM_DATA_DIR="${GENPTM_DATA_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../Datasets}"

cd "$(dirname "${BASH_SOURCE[0]}")/core_pipeline"

echo "[1/13]   Downloading abstracts from PubTator/Entrez..."
python3 01_1_pubtator_api.py

echo "[2/13]   Splitting abstracts into sentences..."
python3 02_3_get_sentence.py

echo "[3/13]   Detecting candidate modification sites..."
python3 03_3_site_detector_tool.py

echo "[4/13]   Filtering out false-positive sites..."
python3 04_4_site_filter.py

echo "[5/13]   Converting PubTator3 gene/protein XML to JSON..."
python3 05_5_xml_to_json_gene.py

echo "[6/13]   Aligning gene/protein hits to sentence indices..."
python3 06_6_gene_sent_index.py

echo "[7/13]   Merging gene and site annotations..."
python3 07_7_gene_and_site.py

echo "[8/13]   Splitting into one candidate entity per row..."
python3 08_8_site_gene_sep_row.py

echo "[9/13]   Removing PTM-group names mistagged as genes..."
python3 09_9_filter_out_ptm.py

echo "[10/13] Filling in full sentence text..."
python3 10_10_sent_fill.py

echo "[11/13] Building the annotation-review HTML..."
python3 11_14_html_file.py

echo "[12/13] Parsing the reviewed HTML into instance spreadsheets..."
python3 12_annotation_file.py

echo "[13/13] Applying the Table 1 MODIFICATION/GROUP/PROTEIN/SITE mapping..."
python3 13_apply_mapping.py

echo
echo "Instance creation done. Next: label each instance in mapped_entities.xlsx"
echo "(Section 4.1). The resulting Sentence/Label CSV is what"
echo "Codes/BERT_Model/01_train_model.py expects."
