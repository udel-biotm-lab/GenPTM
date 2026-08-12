"""1_pubtator_api.py

Grabs the raw abstracts.

Given a list of PMIDs, pulls each abstract's BioC-XML and plain text via the PubTator3/Entrez API and saves them to disk.

Expects: A text file of PMIDs, one per line.
Produces: Per-PMID BioC-XML files and plain-text abstract files.

Note: file paths come from config.py, one level up. Edit that
file -- not this one -- to point the pipeline at your own data.
"""


import requests
import os
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config

# Define the base directory relative to the script location
base_dir = os.path.dirname(os.path.abspath(__file__))
print(base_dir)


# Define the relative paths
pmid_file_path = config.PMID_FILE
output_dir = os.path.join(base_dir, '../biocxml_Sumo_Annot')
text_output_dir = os.path.join(base_dir, '../Sumo_Annot_Text')

# Create the output directories if they don't exist
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

if not os.path.exists(text_output_dir):
    os.makedirs(text_output_dir)

# Read the PMIDs from the text file
with open(pmid_file_path, 'r') as file:
    pmids = [line.strip() for line in file if line.strip()]

# Base URL for the PubTator API
base_url = "https://www.ncbi.nlm.nih.gov/research/pubtator3-api/publications/export/biocxml?pmids="

# Function to extract title and abstract from XML and save as text file
def extract_and_save_text(xml_path, pmid, text_output_dir):
    tree = ET.parse(xml_path)
    root = tree.getroot()

    title = ""
    abstract = ""

    for document in root.findall('document'):
        for passage in document.findall('passage'):
            passage_type = passage.find('infon[@key="type"]').text
            text = passage.find('text').text if passage.find('text') is not None else ""
            
            if passage_type == "title":
                title = text
            elif passage_type == "abstract":
                abstract = text
    
    merged_text = f"{title} {abstract}"
    
    # Save the merged text to a file
    text_output_file = os.path.join(text_output_dir, f"{pmid}.txt")
    with open(text_output_file, 'w') as file:
        file.write(merged_text)
    print(f"Text file saved successfully for PMID: {pmid}")

# Iterate through each PMID and make individual requests
for pmid in pmids:
    url = f"{base_url}{pmid}"
    
    while True:
        # Make the HTTP GET request without the Accept header
        response = requests.get(url)
        
        # Check if the request was successful
        if response.status_code == 200:
            # Save the response content as a file in the output directory
            output_file = os.path.join(output_dir, f"{pmid}.xml")
            with open(output_file, "wb") as file:
                file.write(response.content)
            print(f"XML file saved successfully for PMID: {pmid}")
            
            # Extract title and abstract and save as text file
            extract_and_save_text(output_file, pmid, text_output_dir)
            break  # Exit the loop and move to the next PMID
        elif response.status_code == 429:
            # Handle rate limiting
            retry_after = int(response.headers.get('Retry-After', 1))
            print(f"Rate limit exceeded. Retrying after {retry_after} seconds...")
            time.sleep(retry_after)
        else:
            # Print the error message and headers to understand the supported formats
            try:
                error_message = response.json()
                print(f"Failed to retrieve data for PMID: {pmid}. HTTP Status Code: {response.status_code} Content-Type: {response.headers.get('Content-Type')} Error: {error_message}")
            except ValueError:
                print(f"Failed to retrieve data for PMID: {pmid}. HTTP Status Code: {response.status_code} Content-Type: {response.headers.get('Content-Type')} No JSON error message found.")
            break  # Exit the loop and move to the next PMID

