"""6_gene_sent_index.py

Lines up genes with sentences.

Fuzzy-matches each gene/protein annotation against the sentence spreadsheet from step 2 so every mention knows which sentence it's in.

Expects: gene_annotations.json (step 5) and sentence_details.xlsx (step 2).
Produces: updated_gene_annotations.json, now with a Sent_Index on every mention.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import json
import os
import pandas as pd
from fuzzywuzzy import fuzz

# Function to match sentences and replace with sentenceIndex
def match_sentences_and_update_json(json_file, excel_file, output_json_file):
    # Load the gene annotations from the JSON file
    with open(json_file, 'r') as file:
        gene_annotations = json.load(file)
        # Print gene_annotations for debugging
        print("Gene Annotations:")
        print(gene_annotations[:5])  # Print the first 5 entries for brevity

    # Load the sentence index data from Excel
    sent_data = pd.read_excel(excel_file)
    # Print sent_data for debugging
    print("Sentence Data from Excel:")
    print(sent_data.head())

    # Preprocess sentences for better matching
    def preprocess_sentence(sentence):
        return sentence.strip().lower()

    sent_data['sent_text'] = sent_data['sent_text'].apply(preprocess_sentence)
    sent_data['docId'] = sent_data['docId'].astype(str)
    # Print preprocessed sent_data for debugging
    print("Preprocessed Sentence Data:")
    print(sent_data.head())

    # Function to match sentences using fuzzy logic
    def get_best_sentence_index(doc_id, sentence):
        sentence = preprocess_sentence(sentence)
        candidates = sent_data[sent_data['docId'] == doc_id]
        # Print candidates for debugging
        print(f"Candidates for docId {doc_id}:")
        print(candidates)
        best_match = None
        highest_score = 0
        for _, row in candidates.iterrows():
            score = fuzz.token_sort_ratio(sentence, row['sent_text'])
            # Print score for debugging
            print(f"Comparing: \nJSON Sentence: {sentence}\nExcel Sentence: {row['sent_text']}\nScore: {score}\n")
            if score > highest_score:
                highest_score = score
                best_match = row

        if best_match is not None and highest_score > 85:  # Adjust the threshold as needed
            return best_match['sent_index']
        else:
            print(f"No match found for sentence: '{sentence}' with highest score: {highest_score}")
            return None

    # Replace sentence with sentenceIndex in gene annotations
    for annotation in gene_annotations:
        sentence = annotation.get('sentence', '')
        doc_id = annotation.get('docId', '')
        sentence_index = get_best_sentence_index(doc_id, sentence)
        if sentence_index is not None:
            annotation['sentenceIndex'] = sentence_index
        annotation.pop('sentence', None)

    # Save the updated gene annotations to a new JSON file
    with open(output_json_file, 'w') as file:
        json.dump(gene_annotations, file, indent=4)

    print(f"Gene annotations have been updated and saved to {output_json_file} successfully.")


base_dir = os.path.dirname(os.path.abspath(__file__))
# Input files
json_file = os.path.join(base_dir, '../Outputs/gene_annotations.json')
excel_file = os.path.join(base_dir, '../Outputs/sentence_details_test.xlsx')
output_json_file = os.path.join(base_dir, '../Outputs/updated_gene_annotations.json')

# Match sentences and update JSON
match_sentences_and_update_json(json_file, excel_file, output_json_file)
