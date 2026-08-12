"""
model.py
========
Shared BiomedBERT-based classifier, tokenisation helper and PyTorch Dataset
used by both 01_train_model.py and 02_evaluate_model.py.

This factors out the model/data code that was duplicated across the two
original notebooks (Codes/Train and Test/cls_only.ipynb and
sumo_test_cls_only.ipynb) so that training and evaluation always use exactly
the same architecture and tokenisation.

Corresponds to paper Section 3.2.2 ("Transformer-based Language Model") and
Fig. 3 ("Overview of the BERT-based Training Model").
"""

import torch
import torch.nn as nn
from torch.utils.data import Dataset

# Pretrained backbone used in the paper (BiomedBERT, Gu et al. 2021),
# fine-tuned with two new special tokens marking the candidate entity.
DEFAULT_MODEL_NAME = "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext"
ENTITY_START_TOKEN = "[E]"
ENTITY_END_TOKEN = "[/E]"
MAX_SEQ_LEN = 512


def tokenize_and_extract_entity_indices(sentences, tokenizer, max_length=MAX_SEQ_LEN):
    """Tokenise a list of generalized-representation sentences (each containing
    exactly one [E] ... [/E] marked candidate entity, see Fig. 2 of the paper)
    and locate the token positions of the entity markers.

    Returns four stacked tensors: input_ids, attention_masks,
    entity_start_positions, entity_end_positions.
    """
    input_ids, attention_masks = [], []
    entity_start_positions, entity_end_positions = [], []

    e_id = tokenizer.convert_tokens_to_ids(ENTITY_START_TOKEN)
    e_end_id = tokenizer.convert_tokens_to_ids(ENTITY_END_TOKEN)

    for sentence in sentences:
        encoded = tokenizer.encode_plus(
            sentence,
            add_special_tokens=True,
            max_length=max_length,
            padding="max_length",
            truncation=True,
            return_attention_mask=True,
            return_tensors="pt",
        )
        ids = encoded["input_ids"].squeeze()
        input_ids.append(ids)
        attention_masks.append(encoded["attention_mask"].squeeze())

        start_index = (ids == e_id).nonzero(as_tuple=True)[0]
        end_index = (ids == e_end_id).nonzero(as_tuple=True)[0]

        # Default to 0 if a marker is missing (should not happen for
        # well-formed instances, but avoids a hard crash on malformed rows).
        entity_start_positions.append(start_index[0] if len(start_index) > 0 else torch.tensor(0))
        entity_end_positions.append(end_index[0] if len(end_index) > 0 else torch.tensor(0))

    return (
        torch.stack(input_ids),
        torch.stack(attention_masks),
        torch.stack(entity_start_positions),
        torch.stack(entity_end_positions),
    )


def load_tokenizer_and_backbone(model_name=DEFAULT_MODEL_NAME):
    """Load the BiomedBERT tokenizer/backbone and register the [E]/[/E]
    entity-boundary markers described in Section 3.2.1."""
    from transformers import AutoModel, BertTokenizerFast

    tokenizer = BertTokenizerFast.from_pretrained(model_name)
    tokenizer.add_tokens([ENTITY_START_TOKEN, ENTITY_END_TOKEN])

    backbone = AutoModel.from_pretrained(model_name)
    backbone.resize_token_embeddings(len(tokenizer))
    return tokenizer, backbone


class ProteinSiteDataset(Dataset):
    """Wraps tokenised instances (+ optional binary labels) for the
    DataLoader. One instance = one sentence with a single marked candidate
    entity (protein or site)."""

    def __init__(self, input_ids, masks, start_positions, end_positions, labels=None):
        self.input_ids = input_ids
        self.masks = masks
        self.start_positions = start_positions
        self.end_positions = end_positions
        self.labels = labels

    def __len__(self):
        return len(self.input_ids)

    def __getitem__(self, idx):
        item = {
            "input_ids": self.input_ids[idx],
            "attention_mask": self.masks[idx],
            "start_position": self.start_positions[idx],
            "end_position": self.end_positions[idx],
        }
        if self.labels is not None:
            item["labels"] = self.labels[idx]
        return item


class BERT_Arch(nn.Module):
    """Binary "modified" / "not modified" classifier on top of BiomedBERT.

    Matches Fig. 3 of the paper: the final-layer [CLS] embedding (768-dim) is
    passed through a 768x512 fully connected layer, dropout, a 512x2
    classification layer and a log-softmax over {not modified, modified}.

    start_pos / end_pos (the token positions of [E] / [/E]) are accepted for
    API compatibility with the entity-span-concatenation variant explored
    during development, but the released architecture uses only the [CLS]
    embedding, so they are not currently used in the forward pass.
    """

    def __init__(self, bert):
        super().__init__()
        self.bert = bert
        self.fc1 = nn.Linear(768, 512)
        self.dropout = nn.Dropout(0.1)
        self.fc2 = nn.Linear(512, 2)
        self.softmax = nn.LogSoftmax(dim=1)

    def forward(self, sent_id, mask, start_pos=None, end_pos=None):
        outputs = self.bert(sent_id, attention_mask=mask)
        cls_hs = outputs.last_hidden_state[:, 0, :]  # [CLS] token embedding

        x = self.fc1(cls_hs)
        x = self.dropout(x)
        x = self.fc2(x)
        x = self.softmax(x)
        return x
