# VCE Mathematics Question Bank

The 2026 pilot transcribes all 161 numbered questions in seven VCE mathematics
papers. The archive also includes all nine questions from 2025 Mathematical Methods
Examination 1. Each entry keeps the original paper, section, question number, marks,
part labels and PDF pages. Each question has an independent study guide with hints,
a checkpoint, a worked solution and a related practice item.
Question wording and mathematical notation follow the pinned public VCAA editions.
See the source notes below for two figures omitted from the official Foundation paper.

| 2026 pilot subject | LaTeX entry point | Papers | Indexed | Transcribed | Marks |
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
editable LaTeX from the question bank. Pandoc reads the source and KaTeX typesets
its equations at build time, following the
[IOAA guide pipeline](https://github.com/adrianIam/IOAA/blob/main/scripts/generate-official-previews.mjs).
The pinned KaTeX package supplies local fonts and CSS, and each equation includes
MathML for accessibility. Unsupported LaTeX stops the build with the question
or guide that needs review. Where transcription is pending, the guide links to
the official question. Each pilot
guide has an independent checkpoint and a related activity. Guides show
placeholders while official answers and marking schemes are pending.

On an exam index, **Copy all questions** copies the full paper's questions from
the LaTeX bank. The clipboard text uses LaTeX equation delimiters, tab-separated
table rows and links to the figures. In Word, paste an expression without its
outer delimiters into a LaTeX equation field to typeset it. The button is
available once the whole paper has been transcribed.

### Extend the archive

- Register a subject in [site/subjects.json](site/subjects.json) using a stable
  URL slug and its learning-area name. Study flows and catalogue navigation are
  shared across subjects.
- Put papers in one [site/archive/](site/archive/) JSON file per exam year. Paper
  IDs are scoped to their subject and year. LaTeX papers use `bank` to reference a
  record from [data/papers.json](data/papers.json) that identifies the exam year,
  pinned source and per-paper table. Other papers can supply `source` and a
  `questions` array directly, with each item's `ref`, `topic`, `marks`, optional
  `section`, and optional `first`, `last`, `open` and `note` fields. Paper
  `date`, `minutes` and `equipment` are optional.
- Add a [site/guides/](site/guides/) JSON file keyed by year. Keys are
  `bank-id:ref` for LaTeX-bank papers, or `subject-id/paper-id:ref` for other
  subjects. Each guide contains a follow-up hint, a checkpoint and an
  activity. The opening focus line is optional. Maths bank guides load their first
  hint and solution from LaTeX. Other guides can use `hintMarkdown` and
  `workedMarkdown` in their JSON.
  Add HTTPS URLs in `officialAnswer` and `markingScheme` as these become available.
- Add reviewed question LaTeX and figure records under
  [transcriptions/](transcriptions/). The website uses these files directly.
- Guide URLs include subject, year, paper and question. Use a new archive file
  when adding an exam year so those URLs and saved practice remain stable.

## Maintain the LaTeX question bank

Keep the bank organised by subject and paper. Routine updates maintain the
editable LaTeX and rebuild the website. Generate a PDF only when explicitly
requested. Official VCAA PDFs remain the reference for checking transcriptions.

Use the [transcription format and source receipts](transcriptions/) when adding
a paper or correcting a statement. From the repository root, run
`python3 tools/bank.py verify --with-transcriptions` to check the transcription
records and pinned exam papers. Source verification uses Python and Poppler's
`pdftotext`.

## Add a guide or official source

Keep the question tables, `guides.tex` and `official.tex` together in
the subject folder for the 2026 pilot or in its year subfolder for other years.
Stable keys combine the paper identifier and original question number, for
example `methods-2:B1` and `general-1:Q2`. Use the same key for a `\Hint` and
`\Worked` entry. Add a `\OfficialAnswer` entry when the examiner's report
includes a sample answer. Include the report's HTTPS URL as `assessmentReport`
in the paper's archive record and link the official marking guide as
`assessmentGuide` when available. See the 2025 Mathematical Methods
[sample answers](methods/2025/official.tex) for an example.

Edit the per-paper TSV to change catalogue entries, then run
`python3 tools/bank.py generate` to refresh the LaTeX tables.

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
  [VCAA examination archive](https://www.vcaa.vic.edu.au/assessment/vce/examination-specifications-past-examinations-and-examination-reports/examination-specifications-past-examinations-and-external-assessment-reports)
  and the [VCAA copyright policy](https://www.vcaa.vic.edu.au/footer/copyright).
