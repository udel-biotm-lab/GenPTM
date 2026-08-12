"""txt_to_pubtator.py

Converts plain abstract text into PubTator input format, for anyone swapping in GNorm2 instead of PubTator3 at step 5.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import os
import re

INPUT_DIR = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Sumo_Annot_Text"
OUTPUT_DIR = "/home/shovan/nlputils/EDG_framework/GNorm2/input"

os.makedirs(OUTPUT_DIR, exist_ok=True)

def split_title_abstract(text):
    """
    First sentence = title
    Remaining text = abstract
    """
    text = " ".join(text.strip().split())

    match = re.search(r'([.!?])\s+', text)
    if not match:
        return "Untitled", text

    idx = match.end()
    title = text[:idx].strip()
    abstract = text[idx:].strip()

    return title, abstract

for fname in os.listdir(INPUT_DIR):
    if not fname.endswith(".txt"):
        continue

    pmid = os.path.splitext(fname)[0]
    in_path = os.path.join(INPUT_DIR, fname)
    out_path = os.path.join(OUTPUT_DIR, f"{pmid}.pubtator")

    with open(in_path, "r", encoding="utf-8") as f:
        raw_text = f.read()

    if not raw_text.strip():
        print(f"[SKIP] empty file: {fname}")
        continue

    title, abstract = split_title_abstract(raw_text)

    with open(out_path, "w", encoding="utf-8") as w:
        w.write(f"{pmid}|t|{title}\n")
        w.write(f"{pmid}|a|{abstract}\n\n")

    print(f"[OK] {pmid}.pubtator created")

print("Done.")
