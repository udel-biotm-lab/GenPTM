"""
02_evaluate_model.py
=====================
Loads a fine-tuned GenPTM checkpoint and scores it on a held-out PTM test
set at the instance level (Precision/Recall/F1 for the binary
"modified"/"not modified" decision -- see supplementary Table S6/S7 of the
paper). Converted from the original sumo_test_cls_only.ipynb notebook.

These instance-level scores are a diagnostic on the BERT prediction step
only. The paper's headline numbers (Table 2) are computed at the abstract
level, after Codes/Post_Processing resolves coreference and
site-to-protein association on top of this script's predictions -- see
Codes/BERT_Model/README.md for how the two stages connect.

Input
-----
A CSV/XLSX test file (Datasets/Testing/...) with at least:
    PMID, Sent_Index, Sentence, Entity, Protein, Site, Label

Output
------
- Console Accuracy / Precision / Recall / F1.
- <outputs>/predictions.xlsx: PMID, Sent_Index, Entity, Protein, Site,
  Prediction -- this is the file Codes/Post_Processing/run_pipeline.sh
  expects as its input.
- <outputs>/mismatched_predictions.txt: sentences the model got wrong, for
  error analysis (as used in the Section 6.1 discussion).

Usage
-----
    python 02_evaluate_model.py
    GENPTM_TEST_FILE=/path/to/Final_Succinylation_Test.csv python 02_evaluate_model.py
"""

import os

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from torch.utils.data import DataLoader

import config
from model import (
    BERT_Arch,
    ProteinSiteDataset,
    load_tokenizer_and_backbone,
    tokenize_and_extract_entity_indices,
)


def load_test_set():
    path = config.TEST_FILE
    if path.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path, encoding="ISO-8859-1")
    if df.columns[0] != "PMID":
        df.rename(columns={df.columns[0]: "PMID"}, inplace=True)
    return df


def main():
    device = torch.device(config.DEVICE)
    print(f"Using device: {device}")

    df = load_test_set()
    print("Test label distribution:\n", df["Label"].value_counts())

    tokenizer, backbone = load_tokenizer_and_backbone(config.MODEL_NAME)
    input_ids, masks, starts, ends = tokenize_and_extract_entity_indices(
        df["Sentence"].tolist(), tokenizer
    )
    labels = torch.tensor(df["Label"].tolist())
    dataset = ProteinSiteDataset(input_ids, masks, starts, ends, labels)
    loader = DataLoader(dataset, batch_size=config.BATCH_SIZE, shuffle=False)

    model = BERT_Arch(backbone).to(device)
    model.load_state_dict(torch.load(config.CHECKPOINT_PATH, map_location=device))
    model.eval()

    cross_entropy = nn.CrossEntropyLoss()
    all_preds = []
    with torch.no_grad():
        for batch in loader:
            sent_id = batch["input_ids"].to(device)
            mask = batch["attention_mask"].to(device)
            start_pos = batch["start_position"].to(device)
            end_pos = batch["end_position"].to(device)
            preds = model(sent_id, mask, start_pos, end_pos)
            all_preds.append(preds.detach().cpu().numpy())

    logits = np.concatenate(all_preds, axis=0)
    pred_labels = np.argmax(logits, axis=1)

    true_labels = df["Label"].to_numpy()
    accuracy = accuracy_score(true_labels, pred_labels)
    precision, recall, f1, _ = precision_recall_fscore_support(
        true_labels, pred_labels, average="binary"
    )
    print(f"Accuracy:  {accuracy:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall:    {recall:.4f}")
    print(f"F1:        {f1:.4f}")

    # Predictions -> input for Codes/Post_Processing
    out_cols = {c: df[c] for c in ["PMID", "Sent_Index", "Entity", "Protein", "Site"] if c in df.columns}
    out_df = pd.DataFrame(out_cols)
    out_df["Prediction"] = pred_labels
    pred_path = os.path.join(config.OUTPUTS_DIR, "predictions.xlsx")
    out_df.to_excel(pred_path, index=False)
    print(f"Wrote {pred_path}")

    # Mismatches for error analysis
    mismatches = np.where(pred_labels != true_labels)[0]
    mismatch_path = os.path.join(config.OUTPUTS_DIR, "mismatched_predictions.txt")
    with open(mismatch_path, "w", encoding="utf-8") as f:
        for i in mismatches:
            f.write(f"Text: {df['Sentence'].iloc[i]}\n")
            if "Entity" in df.columns:
                f.write(f"Entity: {df['Entity'].iloc[i]}\n")
            f.write(f"Predicted Label: {pred_labels[i]}, True Label: {true_labels[i]}\n\n")
    print(f"Wrote {mismatch_path}")


if __name__ == "__main__":
    main()
