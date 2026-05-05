# BUGS.md

This file tracks bugs found in the `bibtex-curator` Claude Skill.

## Bug 1: Abstract Missing Despite Being Provided

### Expected Behavior

The user invoked `bibtex-curator`, providing both a PDF file and the publisher's suggested BibTeX information. Both the PDF file and the BibTeX information included the article's abstract.

### Actual Behavior

The output failed to include the abstract field.

### Resolution Plan

1.  Update the skill to extract the abstract from BibTeX information when provided.

2.  Update the tests to check this new functionality.

3.  Update the specs and usage documentation to reflect this change

---