# 2026 VCE Mathematics Question Bank

A pilot transcribing all 161 numbered questions in the seven 2026 VCE mathematics
papers. Each entry keeps the original paper, section, question number, marks,
part labels and PDF pages. Each of the 161 questions has an independent study
guide with hints, a checkpoint, a worked solution and a related practice item.
Question wording and mathematical notation follow the pinned public VCAA editions.
See the source notes below for two figures omitted from the official Foundation paper.

| Subject | LaTeX entry point | Papers | Indexed | Transcribed | Marks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| General Mathematics | [general/bank.tex](general/bank.tex) | 2 | 58 | 58 | 100 |
| Mathematical Methods | [methods/bank.tex](methods/bank.tex) | 2 | 34 | 34 | 120 |
| Specialist Mathematics | [specialist/bank.tex](specialist/bank.tex) | 2 | 37 | 37 | 120 |
| Foundation Mathematics | [foundation/bank.tex](foundation/bank.tex) | 1 | 32 | 32 | 80 |
| All subjects | [bank.tex](bank.tex) | 7 | 161 | 161 | 420 |

## Interactive guide website

Build the static site with Python 3.10+, Node.js 24 and Pandoc 3.1.11.1, then
serve `dist/`.

```sh
npm ci
python3 tools/build_site.py
python3 -m http.server 8000 --directory dist
```

GitHub Pages publishes the generated guide from the root of `main`. Use Pandoc
3.1.11.1 to refresh the published files after editing the guide sources. Build
into a clean output directory and copy that output to the publishing paths.

```sh
output=$(mktemp -d)
python3 tools/build_site.py --output "$output"
for directory in assets how-to-study subjects; do
  rsync -a --delete "$output/$directory/" "$directory/"
done
cp "$output/index.html" index.html
cp "$output/sources/index.html" sources/index.html
```

Commit the updated guide files with their sources. The pull request check
rebuilds the site and compares it with the published files.
[Live guide](https://adrianiam.github.io/VCE/)

The 2026 pilot covers seven papers and includes 161 interactive guides. Practice
mode starts with hints and worked solutions closed. Drafts, checkpoint entries
and practice status stay in the current browser. Question pages and guides use the
same editable LaTeX as the PDF bank. Pandoc reads the source and KaTeX typesets
its equations at build time, following the
[IOAA guide pipeline](https://github.com/adrianIam/IOAA/blob/main/scripts/generate-official-previews.mjs).
The pinned KaTeX package supplies local fonts and CSS, and each equation includes
MathML for accessibility. Unsupported LaTeX stops the build with the question
or guide that needs review. Where transcription is pending, the guide links to
the official question. Each pilot
guide has an independent checkpoint and a related activity. Official answers
and marking schemes have placeholders.

### Extend the archive

- Register a subject in [site/subjects.json](site/subjects.json) using a stable
  URL slug and its learning-area name. Study flows and catalogue navigation are
  shared across subjects.
- Put papers in one [site/archive/](site/archive/) JSON file per exam year. Paper
  IDs are scoped to their subject and year. The 2026 maths papers point to their
  existing bank records using `bank`. Other papers can supply `source` and a
  `questions` array directly, with each item's `ref`, `topic`, `marks`, optional
  `section`, and optional `first`, `last`, `open` and `note` fields. Paper
  `date`, `minutes` and `equipment` are optional.
- Add a [site/guides/](site/guides/) JSON file keyed by year. Keys are
  `bank-id:ref` for LaTeX-bank papers, or `subject-id/paper-id:ref` for other
  subjects. Each guide contains a follow-up hint, a checkpoint and an
  activity. The opening focus line is optional. The maths pilot loads its first
  hint and solution from LaTeX. Other guides can use `hintMarkdown` and
  `workedMarkdown` in their JSON.
  Add HTTPS URLs in `officialAnswer` and `markingScheme` as these become available.
- Add reviewed question LaTeX and figure records under
  [transcriptions/](transcriptions/). The PDF bank and site use the same files.
- Guide URLs include subject, year, paper and question. Use a new archive file
  when adding an exam year so those URLs and saved practice remain stable.

## Build and read

Run these commands from the repository root. Index builds require Python 3.10+
and a standard pdfLaTeX distribution with the packages listed in
[tex/layout.tex](tex/layout.tex). Source checks and the local full build also
require Poppler's `pdftotext`.

```sh
python3 tools/bank.py build
python3 tools/bank.py build --with-transcriptions
python3 tools/bank.py build --subject methods --with-official-pages
```

PDFs go in `build/`. Choose `general`, `methods`, `specialist`, or `foundation`
to build one subject. The default, `all`, builds a combined index. The page
number for each question links to the official paper. A dagger marks a shared
stimulus that begins on an earlier page. Follow **Hint** and **Work** separately
to practise before seeing a solution.

The transcribed edition links each transcribed question reference to its
typeset statement. See the [transcription format and source receipts](transcriptions/)
to add a paper or correct an existing statement.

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

- The public Foundation Mathematics PDF omits the B6 attendance graph. The
  transcribed question uses the [separately supplied graph](transcriptions/foundation/figures/b6-beach-visitors.png),
  which credits Life Saving Victoria. The [supplementary table](foundation/supplements/b6-beach-attendance.json)
  gives estimates measured from the bar heights.
- The official Foundation Mathematics PDF omits the cappuccino price
  material for B9(b).
- Specialist Mathematics Examination 2, Section B, Question 4(c)(i) uses the
  coefficient set in the corrected official PDF.
- © Victorian Curriculum and Assessment Authority. Questions and diagrams are
  reproduced with permission. Each question page links to the relevant
  official paper. See the
  [Victorian Government's list of the 2026 papers](https://www.vic.gov.au/vcaa-examinations-2026)
  and the [VCAA copyright policy](https://www.vcaa.vic.edu.au/footer/copyright).
