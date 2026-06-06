
cd /home/shovan/nlputils
. env2/bin/activate
. ./scripts/export_path.sh


cd /home/shovan/nlputils/EDG_framework/Annotators_Data
rm -r biocxml_Sumo_Annot
rm -r Sumo_Annot_Text
rm -r Outputs

cd /home/shovan/nlputils/EDG_framework/Annotators_Data/Scripts

python3 1_pubtator_api.py && echo "1_pubtator_api.py executed successfully"
python 2_sentence.py && echo "3_get_sentence.py executed successfully"
python3 3_site_detector_tool.py && echo "3_site_detector_tool.py executed successfully"
python3 4_site_filter.py && echo "4_site_filter.py executed successfully"
python3 5_xml_to_json_gene.py && echo "5_xml_to_json_gene.py executed successfully"
python3 6_gene_sent_index.py && echo "6_gene_sent_index.py executed successfully"
python3 7_gene_and_site.py && echo "7_gene_and_site.py executed successfully"
python3 8_site_gene_sep_row.py && echo "8_site_gene_sep_row.py executed successfully"
python3 9_filter_out_ptm.py && echo "9_filter_out_ptm.py executed successfully"
python3 10_sent_fill.py && echo "10_sent_fill.py executed successfully"
python3 14_html_file.py && echo "14_html_file.py executed successfully"
python3 annotation_file.py && echo "annotation_file.py executed successfully"