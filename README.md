# GenPTM

GenPTM pulls information about protein post-translational modifications
(PTMs) out of PubMed abstracts: which protein got modified, at which
site, and by which PTM. It's the code behind the paper *"GenPTM: A
Generalizable Framework for Protein Post-Translational Modification
Information Extraction from the Scientific Literature."*

The original working code was a pile of scripts split across folders with
inconsistent numbering, hard-coded personal file paths, and no real
explanation of how one script's output fed the next. This version keeps
every script's original logic untouched, but organizes it into the three
stages the paper itself describes, with a README and a short explanation
at the top of each script so you can actually tell what's going on.

## The three stages

**Instance Creation** (`Codes/Instance_Creation/`) takes a list of PMIDs
and turns them into model-ready sentences: it downloads the abstracts,
finds candidate proteins and modification sites, and marks one candidate
entity per sentence with `[E]...[/E]` tags. This matches Section 3.2.1
and Figure 1 of the paper.

**BERT Model** (`Codes/BERT_Model/`) is the classifier itself -- a
fine-tuned BiomedBERT that looks at one of those marked sentences and
decides whether the entity is actually modified. This is Section 3.2.2
and Figure 3.

**Post-Processing** (`Codes/Post_Processing/`) takes the model's
one-entity-at-a-time predictions and stitches them back into whole
answers: resolving pronouns and other references, then working out which
protein a given site actually belongs to. This is where the numbers in
Table 2 of the paper come from (Section 3.3, Figure 4).

Each stage folder has its own README with a script-by-script rundown, and
`docs/ARCHITECTURE.md` walks through how the three stages connect end to
end. If you're trying to reproduce the training setup specifically,
`docs/REPRODUCIBILITY.md` has the model architecture, hyperparameters,
and hardware details.

## Layout

```
GenPTM/
├── run_all.sh                    runs all three stages in order
├── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   └── REPRODUCIBILITY.md
├── Codes/
│   ├── Instance_Creation/
│   │   ├── README.md
│   │   ├── run_pipeline.sh       runs core_pipeline/ scripts in order
│   │   ├── core_pipeline/        the 12 scripts run_pipeline.sh calls
│   │   └── auxiliary/            earlier/alternate scripts, not called
│   │                              by run_pipeline.sh (see README)
│   ├── BERT_Model/
│   │   ├── README.md
│   │   ├── config.py             paths + hyperparameters
│   │   ├── model.py              the classifier + dataset code
│   │   ├── 01_train_model.py
│   │   ├── 02_evaluate_model.py
│   │   └── predict_sentence.py   quick single-sentence check
│   └── Post_Processing/
│       ├── README.md
│       ├── run_pipeline.sh       runs core_pipeline/ scripts in order
│       ├── core_pipeline/        the 16 scripts run_pipeline.sh calls
│       └── auxiliary/
├── Datasets/                     training and testing spreadsheets
└── Weights/                      Git LFS pointer files, see below
```

Numeric prefixes on the `core_pipeline/` filenames (`01_`, `02_`, ...)
just make the folder listing sort in the order the scripts actually run;
the original filenames are still there after the prefix.

## Getting started

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm

bash run_all.sh
```

Or run one stage at a time -- for example, to just evaluate an existing
checkpoint:

```bash
cd Codes/BERT_Model && python 02_evaluate_model.py
```

Before you run anything, take a look through `Codes/Instance_Creation/`
and `Codes/Post_Processing/`. A lot of those scripts still have absolute
paths pointing at the original author's machine (things like
`/home/shovan/...`), so you'll need to redirect those to your own data
directories first. Each stage README calls this out again.

## Model weights

The files in `Weights/` are Git LFS pointers, not the actual ~400 MB
checkpoints -- LFS objects couldn't be fetched in the environment this
was put together in. Pull them with `git lfs pull` somewhere that has LFS
access, or just retrain from scratch with `Codes/BERT_Model/01_train_model.py`
using the data in `Datasets/Training/`.

## Data

`Datasets/Training/` and `Datasets/Testing/` hold the annotated corpora
described in Sections 4.2 and 4.3 of the paper (five well-studied PTMs
for training; three PTM groups of varying frequency for testing). These
are unchanged from the original repository.

## Citing this work

If you use GenPTM, please cite the paper, Bhowmik et al., "GenPTM: A Generalizable Framework for Protein Post-Translational Modification Information Extraction from the Scientific Literature"
