"""
01_train_model.py
==================
Fine-tunes BiomedBERT as the GenPTM entity classifier (paper Section 3.2.2,
Fig. 3). Converted from the exploratory notebook Codes/Train and Test/
cls_only.ipynb into a runnable, documented script.

Input
-----
A CSV of model-ready instances produced by the Instance Creation stage
(Codes/Instance_Creation) plus manual PTM-Modification/Group labeling, with at
least the columns:
    Sentence  -- the generalized-representation sentence, containing one
                 [E] ... [/E] marked candidate protein or site and the
                 MODIFICATION/GROUP placeholder (see paper Section 3.2.1)
    Label     -- 1 if the marked entity is truly modified, else 0

Output
------
- A model checkpoint (state_dict) written to config.CHECKPOINT_PATH
  whenever validation loss improves.
- Console log of per-epoch train/validation loss.

Usage
-----
    python 01_train_model.py
    GENPTM_TRAIN_CSV=/path/to/train.csv python 01_train_model.py
"""

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.model_selection import train_test_split
from sklearn.utils import class_weight
from torch.optim.lr_scheduler import ReduceLROnPlateau
from torch.utils.data import DataLoader

import config
from model import (
    BERT_Arch,
    ProteinSiteDataset,
    load_tokenizer_and_backbone,
    tokenize_and_extract_entity_indices,
)


def load_datasets():
    dataset = pd.read_csv(config.TRAIN_CSV, encoding="ISO-8859-1")
    train_df, val_df = train_test_split(
        dataset,
        test_size=config.VAL_SPLIT,
        random_state=config.RANDOM_SEED,
        stratify=dataset["Label"],
    )
    print(f"Train shape: {train_df.shape}, Validation shape: {val_df.shape}")
    return train_df, val_df


def build_loader(df, tokenizer, shuffle):
    input_ids, masks, starts, ends = tokenize_and_extract_entity_indices(
        df["Sentence"].tolist(), tokenizer
    )
    labels = torch.tensor(df["Label"].tolist())
    data = ProteinSiteDataset(input_ids, masks, starts, ends, labels)
    return DataLoader(data, batch_size=config.BATCH_SIZE, shuffle=shuffle)


def run_epoch(model, loader, cross_entropy, optimizer, device, train):
    model.train() if train else model.eval()
    total_loss = 0.0
    with torch.set_grad_enabled(train):
        for step, batch in enumerate(loader):
            sent_id = batch["input_ids"].to(device)
            mask = batch["attention_mask"].to(device)
            start_pos = batch["start_position"].to(device)
            end_pos = batch["end_position"].to(device)
            labels = batch["labels"].to(device)

            if train:
                model.zero_grad()

            preds = model(sent_id, mask, start_pos, end_pos)
            loss = cross_entropy(preds, labels)
            total_loss += loss.item()

            if train:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

            if step % 50 == 0 and step != 0:
                phase = "Train" if train else "Eval"
                print(f"  [{phase}] batch {step}/{len(loader)}")

    return total_loss / len(loader)


def main():
    device = torch.device(config.DEVICE)
    print(f"Using device: {device}")

    train_df, val_df = load_datasets()

    tokenizer, backbone = load_tokenizer_and_backbone(config.MODEL_NAME)
    for param in backbone.parameters():
        param.requires_grad = True

    train_loader = build_loader(train_df, tokenizer, shuffle=True)
    val_loader = build_loader(val_df, tokenizer, shuffle=False)

    model = BERT_Arch(backbone).to(device)
    optimizer = torch.optim.Adam(
        model.parameters(), lr=config.LEARNING_RATE, weight_decay=config.WEIGHT_DECAY
    )
    scheduler = ReduceLROnPlateau(optimizer, mode="min", factor=0.1, patience=3)

    class_weights = class_weight.compute_class_weight(
        "balanced", classes=np.unique(train_df["Label"]), y=train_df["Label"]
    )
    print("Class weights:", class_weights)
    weights = torch.tensor(class_weights, dtype=torch.float).to(device)
    cross_entropy = nn.CrossEntropyLoss(weight=weights)

    best_valid_loss = float("inf")
    for epoch in range(config.NUM_EPOCHS):
        print(f"\nEpoch {epoch + 1}/{config.NUM_EPOCHS}")
        train_loss = run_epoch(model, train_loader, cross_entropy, optimizer, device, train=True)
        valid_loss = run_epoch(model, val_loader, cross_entropy, optimizer, device, train=False)
        scheduler.step(valid_loss)

        print(f"Training Loss:   {train_loss:.3f}")
        print(f"Validation Loss: {valid_loss:.3f}")

        if valid_loss < best_valid_loss:
            best_valid_loss = valid_loss
            torch.save(model.state_dict(), config.CHECKPOINT_PATH)
            print(f"Saved new best checkpoint to {config.CHECKPOINT_PATH}")

    print("Training complete.")


if __name__ == "__main__":
    main()
