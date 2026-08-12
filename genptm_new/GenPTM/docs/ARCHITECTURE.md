# How the pipeline fits together

This walks through how the three stages under `Codes/` connect, matching
up with the paper's own description in Sections 3.1 through 3.3 and
Figures 1, 3, and 4.

## The short version

You give GenPTM a list of PMIDs. Instance Creation turns those abstracts
into sentences where one candidate protein or site is marked at a time.
The BERT Model decides, sentence by sentence, whether that marked entity
is actually modified. Post-Processing takes those individual decisions
and reassembles them into whole answers -- this protein, at this site,
by this modification -- one per abstract, which is what actually gets
scored against Table 2 of the paper.

## Instance Creation (Section 3.2.1)

Two separate recognizers run over the abstract text: PubTator3 finds
protein/gene mentions (the paper reports 84.63% F1 for this), and an
in-house regex-based tool finds candidate modification sites, backed by
a lexicon of site-naming patterns stored in MongoDB.

Once both sets of candidates are found, they get merged and split so
that every candidate protein or site becomes its own row -- one marked
entity per sentence, as shown in Figure 2 of the paper. Those sentences
get rendered into an HTML file for a human to check, then parsed back
into structured spreadsheets.

The paper's placeholder substitution -- swapping in generic
`MODIFICATION` / `GROUP` terms for PTM-specific words (Table 1) -- isn't
a script in this codebase. It happens as part of the manual labeling
pass described in Section 4.1. See `Codes/Instance_Creation/README.md`
for how to reproduce it if you're adding a new PTM.

## BERT Model (Section 3.2.2)

One BiomedBERT-based classifier handles every PTM type. Given a sentence
with a single marked entity, it predicts whether that entity is really
modified. The same architecture and the same instance format are used
across all PTMs -- only the training and testing data changes, following
the paper's split into Well-Studied, Other-Frequent, and Low-Frequent PTM
groups (Section 4.3). Details on the model itself are in
`Codes/BERT_Model/README.md` and `docs/REPRODUCIBILITY.md`.

## Post-Processing (Section 3.3)

Because the classifier only ever looks at one entity in one sentence,
two more steps are needed to get to an abstract-level answer:

- **Coreference resolution** links up references like "this protein" or
  "these sites" with a concrete entity mentioned earlier in the sentence,
  the previous sentence, or the abstract's title (Section 3.3.1).
- **Site-to-protein association** figures out which protein a given
  site actually belongs to, using grammar rules modeled on the Extended
  Dependency Graph (EDG) tool, covering active, passive, and nominalised
  sentence forms, plus handling for conjunctive lists and cross-sentence
  references (Section 3.3.2).

## How it's scored (Section 4.4, Table 2)

Everything is evaluated at the abstract level: each unique protein, site,
or `<protein, site>` pair only counts once per abstract, no matter how
many times it's mentioned. The paper reports three separate criteria --
`<protein, site>` pairs, protein-only, and site-only -- each as
micro-averaged Precision, Recall, and F1.
