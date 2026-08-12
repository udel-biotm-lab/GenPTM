"""
config.py
=========
Central place to point the training/evaluation scripts at your data and
output locations, and to record the hyperparameters reported in the paper
(Section 3.2.2). Override any value with an environment variable of the
same name, e.g.:

    GENPTM_TRAIN_CSV=/data/my_train.csv python 01_train_model.py
"""

import os

# --- Paths -------------------------------------------------------------
# This file lives at Codes/BERT_Model/config.py, so we need to go up two
# levels to reach the repo root where Datasets/ and Weights/ live.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATASETS_DIR = os.environ.get("GENPTM_DATASETS_DIR", os.path.join(REPO_ROOT, "Datasets"))
WEIGHTS_DIR = os.environ.get("GENPTM_WEIGHTS_DIR", os.path.join(REPO_ROOT, "Weights"))
OUTPUTS_DIR = os.environ.get("GENPTM_OUTPUTS_DIR", os.path.join(REPO_ROOT, "outputs"))

TRAIN_CSV = os.environ.get(
    "GENPTM_TRAIN_CSV",
    os.path.join(DATASETS_DIR, "Training", "Combined", "Training_Set_Final_CSV.csv"),
)
# Any file under Datasets/Testing/{WS_PTMs,OF_PTMs,LF_PTMs}/*.csv|*.xlsx
TEST_FILE = os.environ.get(
    "GENPTM_TEST_FILE",
    os.path.join(DATASETS_DIR, "Testing", "WS_PTMs", "Ubiq_Final_Test_Set.csv"),
)

CHECKPOINT_PATH = os.environ.get(
    "GENPTM_CHECKPOINT",
    os.path.join(WEIGHTS_DIR, "all_train_cls_biomedbert_jul22.pt"),
)

# --- Model / training hyperparameters (paper Section 3.2.2) ------------
MODEL_NAME = os.environ.get(
    "GENPTM_MODEL_NAME",
    "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext",
)
MAX_SEQ_LEN = 512
BATCH_SIZE = 16
LEARNING_RATE = 2e-5
WEIGHT_DECAY = 0.001          # Adam L2 regularization
NUM_EPOCHS = 10
VAL_SPLIT = 0.1               # paper reports an 80/20 train/validation split for
                               # hyperparameter tuning; the released training
                               # script uses a 90/10 split -- adjust to taste.
RANDOM_SEED = 42
DEVICE = os.environ.get("GENPTM_DEVICE", "cuda:0" if os.environ.get("GENPTM_USE_GPU", "1") == "1" else "cpu")

os.makedirs(OUTPUTS_DIR, exist_ok=True)
