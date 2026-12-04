# Exam question transcriptions

Each paper has a directory named after its ID in [the paper manifest](../data/papers.json).
Put the LaTeX body in `<paper-id>/<reference>.tex` using the original section,
question and part labels. The catalogue supplies the title, question number,
total marks and official page link. Keep the wording, maths, options and tables
editable, with `\item[a.]` or `\item[i.]` for printed part labels and marks beside
the relevant parts. Preserve original references to other questions and pages.

When several questions use the same stimulus, save its wording in a single
lowercase `<name>.tex` file alongside them. Give that file a checksum and any
figure records under `stimuli` in the manifest. Set each affected question's
`stimulus` to that name. Both builds include the shared material with each
question that needs it.

For a source diagram or graph, crop only the figure and include it with
`\includegraphics[width=...]{name.png}`. Put the image in the paper's `figures/`
directory. Name it with lowercase letters, digits and hyphens. The manifest
records the figure's checksum, source PDF page, crop coordinates in PDF points
from the top left, and alternative text for the website. Where an adjacent
table or text was transcribed separately, an `exclude` rectangle records the
area omitted from the figure crop. For a separately supplied PDF, the figure's
`source` record identifies the file and its checksum, and `page` and `clip` refer
to that file.

Compare each transcription with the official paper before recording it in
`manifest.json`. Check the wording, notation, part labels, marks and any
figure, choice, table or shared stimulus. Record the official PDF's
`source_sha256` and each reviewed question file's `sha256` under `questions`.
List figure records under the relevant question's `figures` key. The [first
paper's manifest](methods-1/manifest.json) demonstrates the format.

Check the reviewed LaTeX and build the website from the repository root.
Generate a PDF only when explicitly requested.

```sh
python3 tools/bank.py verify --with-transcriptions
python3 tools/build_site.py
```

© Victorian Curriculum and Assessment Authority. The official questions and
diagrams are reproduced with permission. Current versions are available from
the [VCAA examination archive](https://www.vcaa.vic.edu.au/assessment/vce/examination-specifications-past-examinations-and-examination-reports/examination-specifications-past-examinations-and-external-assessment-reports).
