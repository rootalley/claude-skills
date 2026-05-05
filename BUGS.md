# BUGS.md

This file tracks bugs found in the `bibtex-curator` Claude Skill.

## Bug 1: ISSN Field Formatting is Incorrect

### Expected Behavior

`SPEC.md` says ISSN information should be output like this: `{0262-8856 (print), 1872-8138 (online)}`.

### Actual Behavior

For DOI `10.1016/j.imavis.2018.11.001`, Crossref returned this JSON, which includes the ISSN type:
```
    "ISSN": [
    "0262-8856"
    ],
    "issn-type": [
    {
        "type": "print",
        "value": "0262-8856"
    }
    ],
```

However, the dry-run preview for approval doesn't show the ISSN type:
```
@article{doi_10.1016_j.imavis.2018.11.001,
  author    = {Marrero Fernández, Pedro D. and Guerrero Peña, Fidel A. and Ing Ren, Tsang and Leandro, Jorge J.G.},
  title     = {{Fast and Robust Multiple Colorchecker Detection Using Deep Convolutional Neural Networks}},
  journal   = {{Image and Vision Computing}},
  date      = {2019-01},
  volume    = {81},
  pages     = {15–24},
  issn      = {0262-8856},
  doi       = {10.1016/j.imavis.2018.11.001},
  publisher = {Elsevier BV}
}
```

### Resolution Plan

1.  Crossref will return ISSN type as `print` or `electronic`.
2.  Our `SPEC.md` says to use `print` or `online`, but let's follow Crossref convention. Update `SPEC.md` and any other documents to use `print` or `electronic` instead.
3.  Update the source code to ensure the ISSN types are included in the skill's output.

---

## Bug 2: `file` Field Is Missing

### Expected Behavior

Per SPEC §3.3 step 5, "On approval: appends the entry to the bib, copies the PDF (if any), reports completion." But the field should appear in the dry-run preview before approval, so the user can see what's about to happen. The output should include the `file` field set to `:doi_10.1016_j.imavis.2018.11.001.pdf:PDF`.

### Actual Behavior

The PDF discovery worked (Claude Code found the PDF, the skill ran with it as input), but the resulting entry has no `file` field. 

### Resolution Plan

1.  Update the source code to ensure the `file` field is included in the dry-run preview and eventual output when a PDF file is provided.
2.  Update `SPEC.md` and project documentation as needed to ensure consistency with how the skill works.

---

## Bug 3: Field ordering in the output doesn't match SPEC §7.1.

### Expected behavior

For @article, the SPEC specifies these fields: author, title, journal, date, volume, number, pages, issn, doi, url, abstract, file.

### Actual behavior
The actual output: author, title, journal, date, volume, pages, issn, doi, publisher. The fields are in the correct order, but the publisher field shouldn't appear in @article per the entry types table (§8). The skill is including a field the entry type table says should not appear.

### Resolution plan
1.  Update the source code to ensure it includes the fields specified in the SPEC and maintains the correct order for output.

---
