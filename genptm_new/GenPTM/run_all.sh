#!/bin/bash
# Runs the whole GenPTM pipeline, start to finish: PubMed abstracts in,
# abstract-level PTM predictions out. It's really just a convenience
# wrapper around the three stages under Codes/ -- feel free to run those
# directly instead if you only need one of them.
#
#   1. Codes/Instance_Creation  -- abstracts -> model-ready instances
#      (there's a manual step in between: applying the PTM Modification/
#      Group placeholder mapping and labeling the instances, see
#      Codes/Instance_Creation/README.md)
#   2. Codes/BERT_Model         -- fine-tune and evaluate the classifier
#   3. Codes/Post_Processing    -- turn instance predictions into final,
#      abstract-level Protein / Site / <Protein, Site> predictions
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Stage 1/3: Instance Creation ==="
bash "$ROOT/Codes/Instance_Creation/run_pipeline.sh"

echo
echo "Before moving on, apply the PTM Modification/Group mapping (Table 1"
echo "of the paper) and confirm the labels for each instance. Press Enter"
echo "once Datasets/Training and Datasets/Testing are ready, or Ctrl+C to"
echo "stop here and do that part offline."
read -r _

echo "=== Stage 2/3: BERT Model ==="
cd "$ROOT/Codes/BERT_Model"
python3 01_train_model.py
python3 02_evaluate_model.py
cd "$ROOT"

echo "=== Stage 3/3: Post-Processing ==="
bash "$ROOT/Codes/Post_Processing/run_pipeline.sh"

echo
echo "All done -- see Codes/Post_Processing/core_pipeline for the final,"
echo "abstract-level predictions."
