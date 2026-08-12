"""
predict_sentence.py
====================
Small command-line utility for running GenPTM on a single already-generalized
sentence -- useful for smoke-testing a checkpoint without building a full
test spreadsheet. The sentence must already contain the [E] ... [/E]
entity marker and, where applicable, the MODIFICATION/GROUP placeholder
(paper Section 3.2.1).

Usage
-----
    python predict_sentence.py "Using electrospray ionization mass \
spectroscopy methodology, we found that [E]PROTEIN[/E] is not MODIFIED \
when obtained directly from MTb cultures that are not supplemented with \
glutamine."
"""

import sys

import torch

import config
from model import BERT_Arch, load_tokenizer_and_backbone, tokenize_and_extract_entity_indices


def predict(sentence: str) -> int:
    device = torch.device(config.DEVICE)
    tokenizer, backbone = load_tokenizer_and_backbone(config.MODEL_NAME)
    model = BERT_Arch(backbone).to(device)
    model.load_state_dict(torch.load(config.CHECKPOINT_PATH, map_location=device))
    model.eval()

    input_ids, masks, starts, ends = tokenize_and_extract_entity_indices([sentence], tokenizer)
    input_ids, masks = input_ids.to(device), masks.to(device)
    starts, ends = starts.to(device), ends.to(device)

    with torch.no_grad():
        logits = model(input_ids, masks, starts, ends)
        return int(torch.argmax(logits, dim=1).cpu().numpy()[0])


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    label = predict(sys.argv[1])
    print("Predicted label:", label, "(1 = modified, 0 = not modified)")
