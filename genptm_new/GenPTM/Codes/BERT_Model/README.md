# BERT Model

The classifier at the heart of GenPTM (paper Section 3.2.2, Figure 3): a
fine-tuned BiomedBERT that looks at a sentence with one `[E]...[/E]`
marked candidate entity and decides whether that entity is genuinely
modified.

This started as two separate notebooks
(`cls_only.ipynb` and `sumo_test_cls_only.ipynb` in the original
repository) that each redefined the model and data-loading code from
scratch. They're now three scripts sharing one definition in `model.py`,
so training and evaluation can't quietly drift apart from each other.

| File | What it's for |
|---|---|
| `config.py` | Paths and hyperparameters, all overridable with environment variables |
| `model.py` | The classifier, tokenization, and Dataset class -- shared by both scripts below |
| `01_train_model.py` | Fine-tunes BiomedBERT, saves the checkpoint with the best validation loss |
| `02_evaluate_model.py` | Scores a checkpoint on a test set, writes the predictions Post-Processing needs |
| `predict_sentence.py` | Runs a single hand-written sentence through the model, for a quick check |

## Running it

```bash
python 01_train_model.py
python 02_evaluate_model.py
python predict_sentence.py "... [E]PROTEIN[/E] ... MODIFIED ..."
```

Point it at different data without touching `config.py`:

```bash
GENPTM_TRAIN_CSV=/data/train.csv \
GENPTM_TEST_FILE=/data/Final_Succinylation_Test.csv \
GENPTM_CHECKPOINT=/data/checkpoints/succinylation.pt \
python 01_train_model.py
```

## How it's built

The backbone is `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext`,
loaded through HuggingFace's `transformers`. Two new tokens, `[E]` and
`[/E]`, get added to the tokenizer to mark the entity boundaries, and the
model's embedding table is resized to match. On top of that sits a small
classification head: the `[CLS]` embedding (768-dim) goes through a
linear layer down to 512, a dropout of 0.1, another linear layer down to
2, and a log-softmax -- giving a "modified" or "not modified" call.

Training uses Adam at a learning rate of 2e-5 with weight decay 0.001,
`ReduceLROnPlateau` on the validation loss, a class-weighted
cross-entropy loss (to offset the imbalance in the training set), a
batch size of 16, and 10 epochs, keeping whichever checkpoint had the
lowest validation loss. Sequences are capped at 512 tokens. One thing
worth flagging: the paper text describes an 80/20 train/validation
split, but the released notebook actually used 90/10 -- `config.py`
defaults to the 90/10 that matches the code, so change `VAL_SPLIT` to
0.2 if you want to match the paper text exactly.

The authors trained on a single NVIDIA A100 (40 GB) with 64 GB of system
RAM. See `../../docs/REPRODUCIBILITY.md` for the full writeup.

## Where this fits in the bigger pipeline

`02_evaluate_model.py` only reports instance-level scores -- one number
per candidate entity, which is what the supplementary tables (S6/S7) in
the paper show. To get the abstract-level Precision/Recall/F1 in Table 2
(Protein, Site, and `<Protein, Site>` pair extraction), you still need to
run `Codes/Post_Processing/run_pipeline.sh` on the predictions this
script writes out.
