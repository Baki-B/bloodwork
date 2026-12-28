---
name: bloodwork
description: Checks a table of data (csv, tsv, xlsx, json, parquet) before anybody analyses it or trains a model on it - answer leaks, columns known only after the answer, wrong answers, impossible values, rows that break the table's own rules, copies, train/test overlap. Use it when someone asks whether their data can be trusted, why a score looks too good, or is about to train a model.
---

# Check a dataset with bloodwork

The tool counts what can be counted. What the columns mean is your part: you can read names, documentation and code, and the tool cannot.

1. Is it there? `bloodwork --version`. If not: `pip install git+https://github.com/Baki-B/bloodwork`
2. Which column should be predicted? Ask if it is not clear. Without one, leave `--target` out.
3. `bloodwork FILE --target COLUMN --ask` prints a question about every column. It shows no rows.
4. Answer it yourself and save the JSON as `bloodwork-notes.json`. Look into the project first: a README, a data dictionary, the code that made the file.
   - `known` is about the moment of the prediction. Something that is filled in with the outcome, or because of it, is `"after"`: a reason for leaving, the length of the call that ended in the sale, a refund.
   - `lowest` and `highest` are limits of the real world, not of this file. Leave them `null` rather than guess.
   - If you do not know, write `"unsure"`, and ask the person about those columns that matter.
5. `bloodwork FILE --target COLUMN --notes bloodwork-notes.json --json` tests everything with what you wrote. Add `--test OTHER_FILE` when there is a second file.
6. Tell the person what was found, critical things first: the column, the rows, what it costs in points, what to do. Say which findings rest on your own notes, so that they can correct them. `says` holds a sentence for every finding.
7. `--repair` writes a script. Show it before you run it. It writes a new file and leaves the old one alone.

A flag is a question, not a verdict. Do not call an answer wrong, or a row a copy, before somebody has looked at it.
