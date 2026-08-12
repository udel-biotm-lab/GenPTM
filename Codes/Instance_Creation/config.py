"""config.py

One place to point the Instance Creation pipeline at your own data.
Every script in core_pipeline/ imports its file paths from here, so a
fresh clone only needs this file edited (plus a PMID list and, for step
3, a MongoDB lexicon -- see README.md) to run end to end on a new set of
abstracts.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "Outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Step 1: text file of PMIDs to pull abstracts for, one per line.
PMID_FILE = os.path.join(BASE_DIR, "pmids.txt")

# Step 13: mapping table for the PTM you're processing -- pick a file from
# mapping_tables/ (see README.md for the list).
MAPPING_TABLE = os.path.join(BASE_DIR, "mapping_tables", "sumo_trigger.xlsx")

# Intermediate files, in the order the pipeline produces/reads them.
SENTENCE_DETAILS_FILE = os.path.join(OUTPUT_DIR, "sentence_details_test.xlsx")
SITE_RESULTS_JSON = os.path.join(OUTPUT_DIR, "pmid_results.json")
FILTERED_SITE_JSON = os.path.join(OUTPUT_DIR, "filtered_pmid_results.json")
GENE_ANNOTATIONS_JSON = os.path.join(OUTPUT_DIR, "gene_annotations.json")
UPDATED_GENE_ANNOTATIONS_JSON = os.path.join(OUTPUT_DIR, "updated_gene_annotations.json")
COMBINED_DATA_FILE = os.path.join(OUTPUT_DIR, "output_combined_data.xlsx")
ROW_SITE_GENE_SEP_FILE = os.path.join(OUTPUT_DIR, "row_site_gene_sep.xlsx")
UPDATED_ROW_SITE_GENE_SEP_FILE = os.path.join(OUTPUT_DIR, "updated_row_site_gene_sep.xlsx")
FOR_HTML_EXCEL_FILE = os.path.join(OUTPUT_DIR, "for_html_excel.xlsx")
REVIEW_HTML_FILE = os.path.join(OUTPUT_DIR, "output_abstracts_with_sites_proteins.html")
EXTRACTED_ENTITIES_FILE = os.path.join(OUTPUT_DIR, "extracted_entities.xlsx")
EXTRACTED_ENTITIES_ANNOTATED_FILE = os.path.join(OUTPUT_DIR, "extracted_entities_annotated.xlsx")
MAPPED_ENTITIES_FILE = os.path.join(OUTPUT_DIR, "mapped_entities.xlsx")
