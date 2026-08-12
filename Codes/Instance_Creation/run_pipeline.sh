#!/bin/bash
# Runs the Instance Creation stage of GenPTM (paper Section 3.2.1, Fig. 1):
# raw PubMed abstracts in, model-ready [E]...[/E] tagged sentences out.
#
# This just calls the 12 scripts in core_pipeline/ in the order they're
# meant to run. A few of them still have absolute paths left over from the
# original author's machine, so open core_pipeline/*.py at least once
# before your first run and point the CONFIG variables near the top of
# each file at wherever you're keeping your data. See README.md for the
# full rundown of what each step expects and produces.
set -e

export GENPTM_DATA_DIR="${GENPTM_DATA_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../Datasets}"

cd "$(dirname "${BASH_SOURCE[0]}")/core_pipeline"

echo "[1/12]  Downloading abstracts from PubTator/Entrez..."
python3 01_1_pubtator_api.py

echo "[2/12]  Splitting abstracts into sentences..."
python3 02_3_get_sentence.py

echo "[3/12]  Detecting candidate modification sites..."
python3 03_3_site_detector_tool.py

echo "[4/12]  Filtering out false-positive sites..."
python3 04_4_site_filter.py

echo "[5/12]  Converting PubTator3 gene/protein XML to JSON..."
python3 05_5_xml_to_json_gene.py

echo "[6/12]  Aligning gene/protein hits to sentence indices..."
python3 06_6_gene_sent_index.py

echo "[7/12]  Merging gene and site annotations..."
python3 07_7_gene_and_site.py

echo "[8/12]  Splitting into one candidate entity per row..."
python3 08_8_site_gene_sep_row.py

echo "[9/12]  Removing PTM-group names mistagged as genes..."
python3 09_9_filter_out_ptm.py

echo "[10/12] Filling in full sentence text..."
python3 10_10_sent_fill.py

echo "[11/12] Building the annotation-review HTML..."
python3 11_14_html_file.py

echo "[12/12] Parsing the reviewed HTML into instance spreadsheets..."
python3 12_annotation_file.py

echo
echo "Instance creation done. Next: apply the PTM Modification/Group"
echo "placeholder mapping from Table 1 of the paper to the sentences in"
echo "extracted_entities_annotated.xlsx and label each instance. The"
echo "resulting Sentence/Label CSV is what Codes/BERT_Model/01_train_model.py"
echo "expects."
