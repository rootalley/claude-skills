# Entry types reference

Supported BibLaTeX entry types, their required (R) and optional (O) fields, and formatted examples.

Fields marked N are not used for that entry type and will be ignored if present.

---

## @article — Journal article

**Required:** `author`, `title`, `journal`, `date`, `volume`

```bibtex
@article{doi_10.1037_0096-3445.137.2.201,
  author   = {Miyake, Akira and Friedman, Naomi P.},
  title    = {{The Unity and Diversity of Executive Functions}},
  journal  = {{Cognitive Psychology}},
  date     = {2000-08},
  volume   = {41},
  number   = {1},
  pages    = {49–100},
  issn     = {0010-0285},
  doi      = {10.1037/0096-3445.137.2.201}
}
```

---

## @book — A book with publisher

**Required:** `author` (or `editor`), `title`, `publisher`, `date`

```bibtex
@book{isbn_978-0-521-65577-4,
  author    = {Baddeley, Alan},
  title     = {{Working Memory, Thought, and Action}},
  date      = {2007},
  publisher = {Oxford University Press},
  isbn      = {978-0-521-65577-4}
}
```

---

## @booklet — Printed work without a publisher

**Required:** `title`, `date`

```bibtex
@booklet{hash_ab12cd34,
  author       = {Smith, John},
  title        = {{A Self-Published Manual}},
  date         = {2022},
  howpublished = {Self-published}
}
```

---

## @incollection — Contribution to an edited collection

**Required:** `author`, `title`, `booktitle`, `editor`, `publisher`, `date`

```bibtex
@incollection{doi_10.1007_978-3-319-20521-5_1,
  author    = {Diamond, Adele},
  title     = {{Executive Functions}},
  booktitle = {{Cognitive and Brain Development}},
  editor    = {Jones, Barry},
  date      = {2015},
  publisher = {Springer},
  pages     = {1–25},
  isbn      = {978-3-319-20521-5},
  doi       = {10.1007/978-3-319-20521-5_1}
}
```

---

## @inbook — Part of a book by the same author

**Required:** `author`, `title`, `booktitle`, `pages`, `publisher`, `date`

Use for a chapter or section in a book where the chapter author is the same as the book author. Use `@incollection` for contributions to edited volumes.

```bibtex
@inbook{isbn_978-0-123-45678-9_ch3,
  author    = {Cohen, Jonathan D.},
  title     = {{The Architecture of Cognitive Control}},
  booktitle = {{Cognitive Neuroscience}},
  date      = {2018},
  publisher = {MIT Press},
  pages     = {45–72},
  isbn      = {978-0-123-45678-9}
}
```

---

## @inproceedings — Article in conference proceedings

**Required:** `author`, `title`, `booktitle`, `date`

```bibtex
@inproceedings{doi_10.18653_v1_2023.acl-main.1,
  author    = {Lee, Jinhyuk and Kang, Minjoon},
  title     = {{Improving Document Retrieval with Structured Queries}},
  booktitle = {{Proceedings of the 61st Annual Meeting of the ACL}},
  date      = {2023},
  pages     = {1–12},
  doi       = {10.18653/v1/2023.acl-main.1}
}
```

---

## @proceedings — Conference proceedings volume

**Required:** `editor`, `title`, `date`

```bibtex
@proceedings{isbn_978-1-450-39999-0,
  editor     = {Chen, Wei and Liu, Yang},
  title      = {{Proceedings of the 40th International Conference on Machine Learning}},
  date       = {2023},
  publisher  = {PMLR},
  eventtitle = {ICML 2023}
}
```

---

## @manual — Technical documentation

**Required:** `title`, `date`

```bibtex
@manual{hash_77ab1234,
  author       = {{R Core Team}},
  title        = {{R: A Language and Environment for Statistical Computing}},
  date         = {2023},
  organization = {R Foundation for Statistical Computing},
  url          = {https://www.R-project.org/}
}
```

---

## @thesis — Thesis or dissertation

**Required:** `author`, `title`, `type`, `institution`, `date`

The `type` field should be `"phdthesis"` or `"mastersthesis"`.

```bibtex
@thesis{hash_99bc5678,
  author      = {Friedman, Naomi P.},
  title       = {{Individual Differences in Executive Functions}},
  type        = {phdthesis},
  institution = {University of Michigan},
  date        = {2001}
}
```

---

## @report — Technical or research report

**Required:** `author`, `title`, `type`, `institution`, `date`

```bibtex
@report{hash_44ef9012,
  author      = {Smith, Jane},
  title       = {{Annual Cognitive Science Survey}},
  type        = {Technical Report},
  institution = {Cognitive Science Society},
  date        = {2022},
  number      = {TR-2022-01}
}
```

---

## @misc — Miscellaneous

**Required:** `title`

Use for items that do not fit other entry types.

```bibtex
@misc{hash_11ab3456,
  author       = {OpenAI},
  title        = {{GPT-4 Technical Report}},
  date         = {2023},
  howpublished = {Technical report},
  url          = {https://openai.com/research/gpt-4}
}
```

---

## @unpublished — Unpublished work

**Required:** `author`, `title`, `date`, `note`

```bibtex
@unpublished{hash_55cd7890,
  author = {Brown, Alice},
  title  = {{A Preliminary Study of Working Memory}},
  date   = {2023},
  note   = {Manuscript in preparation}
}
```

---

## @online — Online resource or preprint

**Required:** `author`, `title`, `date`

Use for arXiv, bioRxiv, SSRN, and other preprints. Set `eprint` to the identifier, `eprinttype` to the archive name, and `eprintclass` to the subject area when relevant.

```bibtex
@online{doi_10.48550_arxiv.2301.00001,
  author      = {Smith, John A. and Doe, Jane B.},
  title       = {{A New Framework for Understanding Executive Functions}},
  date        = {2023-01-01},
  eprint      = {2301.00001},
  eprinttype  = {arxiv},
  eprintclass = {cs.AI},
  doi         = {10.48550/arxiv.2301.00001}
}
```

---

## Field reference

| Field | Used in | Notes |
|-------|---------|-------|
| `abstract` | most types (optional) | HTML stripped; `%` handled per config |
| `address` | book, thesis, report, etc. | Publisher/institution address |
| `author` | most types | `Family, Given and Family, Given` format |
| `booktitle` | incollection, inbook, inproceedings | Full proceedings or book title |
| `chapter` | incollection, inbook | Chapter or section number |
| `date` | most types | ISO 8601: `2020`, `2020-08`, `2020-08-15` |
| `doi` | most types | Without `https://doi.org/` prefix |
| `edition` | book, incollection | Ordinal string: `"2nd"` |
| `editor` | book, incollection, proceedings | Same format as `author` |
| `eprint` | online | arXiv ID, bioRxiv ID, etc. |
| `eprintclass` | online | Subject class: `"cs.AI"` |
| `eprinttype` | online | Archive name: `"arxiv"`, `"biorxiv"` |
| `file` | most types | Format per `file_field_format` config |
| `howpublished` | booklet, misc | Free-form publication description |
| `institution` | thesis, report | University or research institution |
| `isbn` | book, incollection | Preferred: ISBN-13 |
| `issn` | article | Format per `issn_format` config |
| `journal` | article | Full title, double-braced |
| `note` | unpublished | Free-form note |
| `number` | article, report, proceedings | Issue number or report number |
| `organization` | manual | Issuing organization |
| `pages` | article, incollection, inbook, inproceedings | Separator per `range_separator` config |
| `publisher` | book, incollection, inproceedings, etc. | Publisher name |
| `series` | book, incollection, proceedings | Series name |
| `title` | all types | Double-braced by default |
| `type` | thesis, report | `"phdthesis"`, `"mastersthesis"`, `"Technical Report"`, etc. |
| `url` | most types | Full URL |
| `urldate` | online | ISO 8601 access date |
| `venue` | inproceedings, proceedings | Conference location |
| `version` | online | Software or dataset version |
| `volume` | article, book, proceedings | Volume number |
