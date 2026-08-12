"""2_sentence.py

An earlier sentence splitter that runs on the lab's internal 'protolib'/RPC annotation-store tooling. It won't run outside that infrastructure, and run_pipeline.sh doesn't call it -- kept here for reference only.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


# -*- coding: utf-8 -*-
from __future__ import unicode_literals, print_function
import codecs
import os
import json
import re
import io
from protolib.python import document_pb2, rpc_pb2
from utils.rpc.iterator import request_iter_docs
from utils.rpc import grpcapi
from utils.helper import DocHelper
import pandas as pd

base_dir = os.path.dirname(os.path.abspath(__file__))
output_folder = os.path.join(base_dir, '../Outputs')

# Create the folder if it doesn't exist
if not os.path.exists(output_folder):
    os.makedirs(output_folder)

sentence_file = os.path.join(output_folder, 'sentence_details_test.xlsx')

class np_generator_for_abstract:
    def __init__(self, directory, edgServer, edgServerPort):
        self.directory = directory
        self.edgServer = edgServer
        self.edgServerPort = edgServerPort
        self.pmid_list = self._scan_directory_for_pmids()

    def _scan_directory_for_pmids(self):
        # Scan the directory and return a list of PMIDs based on the file names
        pmids = []
        for filename in os.listdir(self.directory):
            if filename.endswith(".txt"):
                pmid = filename[:-4]  # Remove the .txt extension
                pmids.append(pmid)
        return pmids

    def get_offset(self, proto_obj, doc):
        if isinstance(proto_obj, document_pb2.Sentence.Constituent):
            token_start = doc.token[proto_obj.token_start]
            token_end = doc.token[proto_obj.token_end]
            char_start = token_start.char_start
            char_end = token_end.char_end
            return "{}:{}".format(char_start, char_end)
        else:
            return "{}:{}".format(proto_obj.char_start, proto_obj.char_end)

    def generate_all_np(self, doc):
        np_list = []
        sentence_details = []
        helper = DocHelper(doc)
        sentences = doc.sentence

        for sent_index, sentence in enumerate(sentences):
            # Calculate character start and end by finding the tokens that start and end the sentence
            token_start = next((c.token_start for c in sentence.constituent if c.label == "S"), 0)
            token_end = next((c.token_end for c in sentence.constituent if c.label == "S"), len(doc.token) - 1)
            
            # Ensure the tokens bounds are within the range and get their character positions
            if token_start < len(doc.token) and token_end < len(doc.token):
                char_start = doc.token[token_start].char_start
                char_end = doc.token[token_end].char_end
                sent_text = re.sub("\n", " ", helper.text(sentence))

                sentence_details.append({
                    "docId": doc.doc_id,
                    "sent_index": sent_index,
                    "sent_text": sent_text,
                    "charStart": char_start,
                    "charEnd": char_end
                })
        return sentence_details


    def generate_np_list(self):
        document_list = []
        np_data = []
        all_sentence_details = []

        for pmid in self.pmid_list:
            file_path = os.path.join(self.directory, "{}.txt".format(pmid))
            try:
                with io.open(file_path, 'r', encoding='utf-8') as file:
                    doc_text = file.read()
                raw_doc = document_pb2.Document()
                raw_doc.text = doc_text
                raw_doc.doc_id = pmid
                document_list.append(raw_doc)
            except IOError as e:
                print("Error reading file for PMID {}: {}".format(pmid, e))
                continue

        print("Loaded PMIDs:", [doc.doc_id for doc in document_list])

        requests = request_iter_docs(document_list,
                                     request_size=5,
                                     request_type=rpc_pb2.Request.PARSE_BLLIP)
        responses_queue = grpcapi.get_queue(server=self.edgServer,
                                            port=self.edgServerPort,
                                            request_thread_num=10,
                                            iterable_request=requests)

        for response in responses_queue:
            for doc in response.document:
                sentence_details = self.generate_all_np(doc)
                all_sentence_details.extend(sentence_details)
                print(sentence_details)
        
        df = pd.DataFrame(all_sentence_details, columns=["docId", "sent_index", "sent_text", "charStart", "charEnd"])
        df.to_excel(sentence_file, index=False)  #Change the path of the spreadsheet output here

if __name__ == '__main__':

    #Change the path of the directory folder
    base_dir = os.path.dirname(os.path.abspath(__file__))
    directory_path = os.path.join(base_dir, '../Sumo_Annot_Text')
    edg_server = '127.0.0.1'  #Change the machine address where EDG is installed
    edg_server_port = 8900 #Change the port address which is not blocked by the firewall

    ng = np_generator_for_abstract(directory_path, edg_server, edg_server_port)
    ng.generate_np_list()
    
    '''
    #Change the path of the output json file if necessary
    #json_file_path = 'glygen_large_abstract_np.json'
    with codecs.open(json_file_path, 'w', encoding='utf-8') as jfile:
        json.dump(np_data, jfile, ensure_ascii=False, separators=(', ', ':'))

    print("JSON file saved:", json_file_path)
    '''
