# 2026 VCE Mathematics Question Bank

A LaTeX pilot covering every numbered question in the seven 2026 VCE mathematics
papers. Each entry keeps the original paper, section, question number, marks,
part labels and PDF pages. The 11 pilot guides offer original hints and worked
solutions across all seven papers.

| Subject | LaTeX entry point | Papers | Questions | Marks |
| --- | --- | ---: | ---: | ---: |
| General Mathematics | [general/bank.tex](general/bank.tex) | 2 | 58 | 100 |
| Mathematical Methods | [methods/bank.tex](methods/bank.tex) | 2 | 34 | 120 |
| Specialist Mathematics | [specialist/bank.tex](specialist/bank.tex) | 2 | 37 | 120 |
| Foundation Mathematics | [foundation/bank.tex](foundation/bank.tex) | 1 | 32 | 80 |
| All subjects | [bank.tex](bank.tex) | 7 | 161 | 420 |

## Build and read

Run these commands from the repository root. Index builds require Python 3.10+
and a standard pdfLaTeX distribution with the packages listed in
[tex/layout.tex](tex/layout.tex). Source checks and the local full build also
require Poppler's `pdftotext`.

```sh
python3 tools/bank.py build
python3 tools/bank.py build --subject methods
python3 tools/bank.py build --subject methods --with-official-pages
```

PDFs go in `build/`. Choose `general`, `methods`, `specialist`, or `foundation`
to build one subject. The default, `all`, builds a combined index. The page
number for each question links to the official paper. A dagger marks a shared
stimulus that begins on an earlier page. Follow **Hint** and **Work** separately
to practise before seeing a solution.

The full build fetches and verifies the pinned Victorian Government PDFs and
appends the original question pages locally. Index links then jump to the
embedded pages. Original wording, equations, choices, diagrams and tables come
directly from the source pages. The LaTeX edits the catalogue and the original
guide content. The government papers retain their original layout as PDF pages.
For a build using copies you already have, pass `--from-directory /path/to/papers`
with the canonical filenames listed in [data/papers.json](data/papers.json).

## Add a guide or official source

Each subject folder owns its question tables, `guides.tex`, and `official.tex`.
Stable keys combine the paper identifier and original question number, for
example `methods-2:B1` and `general-1:Q2`. Use the same key for a `\Hint` and
`\Worked` entry. Official answers and marking schemes have their own
placeholders in each subject's `official.tex`.

Edit the per-paper TSV to change catalogue entries, then run
`python3 tools/bank.py generate` to refresh the LaTeX tables. Each index can
also compile directly with pdfLaTeX, for example
`pdflatex methods/bank.tex` from the repository root. Run
`python3 tools/bank.py verify` to compare question headings, sections,
marks and starting pages against all pinned PDFs.

## Source notes

- Foundation Mathematics Section B, Questions 6 and 9 are indexed in full.
  The official PDF omits the beach attendance graph for B6 and the
  cappuccino price material for B9(b).
- Specialist Mathematics Examination 2, Section B, Question 4(c)(i) uses the
  coefficient set in the corrected official PDF.
- The Victorian Curriculum and Assessment Authority owns the original
  examination material. The project links to the original papers, and the
  full-page build uses local copies. See the
  [Victorian Government's list of the 2026 papers](https://www.vic.gov.au/vcaa-examinations-2026)
  and the [VCAA copyright policy](https://www.vcaa.vic.edu.au/footer/copyright).
