# Implementation details

A rundown of what the BERT Model classifier actually is, pulled together
from the released training/evaluation code and checked against the paper
text (Section 3.2.2).

## What it's built with

The model is standard PyTorch plus HuggingFace's `transformers` -- no
custom transformer code, just `AutoModel` and `BertTokenizerFast` loading
`microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext`
(BiomedBERT, Gu et al. 2021) from the HuggingFace Hub. Data handling runs
through `pandas`/`numpy`/`openpyxl`, and metrics come from
`scikit-learn` (`precision_recall_fscore_support`, `accuracy_score`, and
`class_weight` for balancing the loss). The Instance Creation and
Post-Processing stages lean on `spaCy` (the `en_core_web_sm` model),
`regex`, `fuzzywuzzy`, and `BeautifulSoup4`; the site detector also needs
`pymongo` for its pattern lexicon.

## The model itself (Figure 3)

Sentences are tokenized with BiomedBERT's WordPiece tokenizer, extended
with two new special tokens, `[E]` and `[/E]`, that mark where the
candidate entity starts and ends. The embedding table gets resized after
adding those tokens. From there it's a standard 12-layer, 768-hidden
BERT-base encoder -- nothing custom. The final-layer `[CLS]` embedding is
what gets classified: it goes through a linear layer (768 to 512), a
dropout of 0.1, another linear layer (512 to 2), and a log-softmax,
giving `P(not modified)` and `P(modified)`. The whole thing is fine-tuned
end to end -- no layers are frozen.

## How it's trained

Adam optimizer, learning rate 2e-5, weight decay 0.001. A
`ReduceLROnPlateau` scheduler watches the validation loss (factor 0.1,
patience 3) -- this detail isn't in the paper text but is in the code.
The loss is cross-entropy, class-weighted via
`sklearn.utils.class_weight.compute_class_weight("balanced", ...)` to
offset the imbalance in the training set (1,720 positive instances
against 2,323 negative, per Section 4.2). Batch size is 16, sequences are
capped at 512 tokens, gradients are clipped to a max norm of 1.0, and
training runs for 10 epochs, keeping whichever checkpoint had the lowest
validation loss.

One discrepancy worth flagging directly: the paper text says the
train/validation split is 80/20, but the released notebook code actually
performs a stratified 90/10 split (`test_size=0.1`, `random_state=42`).
We're noting this rather than quietly picking one -- if you're trying to
reproduce Table 2 exactly, it's worth confirming which split produced
the reported numbers, or matching the paper text by setting
`VAL_SPLIT = 0.2` in `config.py`.

## Hardware

The authors ran everything on a single NVIDIA A100 PCIe GPU (40 GB) with
64 GB of system RAM, as stated in the paper.

## The rule-based part

Turning the model's one-entity-at-a-time predictions into the
abstract-level numbers in Table 2 is handled by the Post-Processing
stage -- coreference resolution and site-to-protein association, both
implemented as spaCy dependency parses plus hand-written grammar rules
modeled on the Extended Dependency Graph (EDG) tool. None of that has
learned parameters, so it doesn't need a GPU, just CPU time.
