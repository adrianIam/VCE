#!/usr/bin/env python3
"""Generate and verify the VCE question bank, or compile the 2026 edition."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import urllib.request
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "sources"
BUILD = ROOT / "build"
TRANSCRIPTIONS = ROOT / "transcriptions"
SUBJECTS = {
    "general": "General Mathematics",
    "methods": "Mathematical Methods",
    "specialist": "Specialist Mathematics",
    "foundation": "Foundation Mathematics",
}
REFERENCE = re.compile(r"[QAB][1-9][0-9]*")
QUESTION_HEADING = re.compile(r"^\s*Question (\d+)(?: \((\d+) marks?\))?\s*$")
TEX_ESCAPE = str.maketrans({
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "\\": r"\textbackslash{}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


def tex(text):
    return str(text).translate(TEX_ESCAPE)


def macro(name, *args):
    return "\\" + name + "".join("{" + str(arg) + "}" for arg in args) + "\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def selected_pages(paper):
    return set(number for first, last in paper["question_pages"]
               for number in range(first, last + 1))


def read_papers():
    papers = json.loads((ROOT / "data/papers.json").read_text(encoding="utf-8"))
    seen = set()
    for paper in papers:
        key = paper["id"]
        require(key not in seen, f"Duplicate paper {key}")
        seen.add(key)
        url = urlsplit(paper["source"])
        require(url.scheme == "https" and url.hostname and not url.fragment,
                f"{key}: source must be an HTTPS URL without a fragment")
        with (ROOT / paper["table"]).open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source, delimiter="|"))
        expected = []
        for section, (count, marks) in paper["sections"].items():
            records = [row for row in rows if row["ref"].startswith(section)]
            expected.extend(f"{section}{index}" for index in range(1, count + 1))
            require(sum(int(row["marks"]) for row in records) == marks,
                    f"{key} {section}: wrong mark total")
        require([row["ref"] for row in rows] == expected,
                f"{key}: question numbers or section order differ from the cover")
        allowed = selected_pages(paper)
        covered = set()
        supplements = paper.get("supplements", {})
        require(supplements.keys() <= set(expected), f"{key}: unknown supplement question")
        for row in rows:
            key_ref = key + ":" + row["ref"]
            require(REFERENCE.fullmatch(row["ref"]) and row["topic"] and int(row["marks"]) > 0,
                    f"{key_ref}: invalid question record")
            row["first"] = int(row["first"])
            row["last"] = int(row["last"] or row["first"])
            row["open"] = int(row["open"] or row["first"])
            require(row["open"] <= row["first"] <= row["last"],
                    f"{key_ref}: page range is out of order")
            pages = set(range(row["open"], row["last"] + 1))
            require(pages <= allowed, f"{key_ref}: a referenced page is outside the question book")
            covered.update(pages)
            if row["ref"] in supplements:
                path = (ROOT / supplements[row["ref"]]).resolve()
                require(path.is_relative_to(ROOT), f"{key_ref}: supplement path is outside the project")
                series = json.loads(path.read_text(encoding="utf-8"))
                observations = series["observations"]
                require(bool(observations) and all(isinstance(year, int) and 1900 <= year <= 9999
                        and isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
                        for year, value in observations), f"{key_ref}: invalid attendance series")
                years = [year for year, _ in observations]
                require(years == sorted(set(years)), f"{key_ref}: supplement years must be unique and ascending")
                row["supplement"] = series
        require(covered == allowed, f"{key}: question page coverage has gaps")
        paper["questions"] = rows
    return papers


def editorial_groups(papers):
    groups = {}
    for paper in papers:
        directory = (ROOT / paper["table"]).parent
        groups.setdefault(directory, set()).update(
            f"{paper['id']}:{row['ref']}" for row in paper["questions"])
    return groups


def validate_editorial(papers):
    for directory, keys in editorial_groups(papers).items():
        guides = (directory / "guides.tex").read_text(encoding="utf-8")
        official = (directory / "official.tex").read_text(encoding="utf-8")
        references = {}
        for kind, content in (("Hint", guides), ("Worked", guides),
                              ("OfficialAnswer", official), ("OfficialMarking", official)):
            matches = re.findall(r"^\s*\\" + kind + r"\{([^}]+)\}", content, re.MULTILINE)
            references[kind] = set(matches)
            require(len(matches) == len(references[kind]) and references[kind] <= keys,
                    f"{directory}: duplicate or unknown {kind} key")
        require(references["Hint"] == references["Worked"],
                f"{directory}: every guide needs a hint and a worked solution")


def write(path, content):
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8", newline="\n")


def generate(papers):
    comment = "% Generated by tools/bank.py. Edit the corresponding TSV or data/papers.json.\n"
    for paper in papers:
        content = comment + macro("BankPaper", paper["id"], tex(paper["title"]),
                                  tex(paper["exam"]), tex(paper["date"]),
                                  tex(paper["equipment"]), paper["minutes"],
                                  paper["source"])
        section = ""
        for row in paper["questions"]:
            if row["ref"][0] != section:
                if section:
                    content += "\\EndQuestionTable\n"
                section = row["ref"][0]
                heading = {"Q": "Questions", "A": "Section A: multiple choice",
                           "B": "Section B: written response"}[section]
                content += macro("BeginQuestionTable", heading)
            fields = [row["ref"], row["marks"], row["first"], row["last"], row["open"],
                      row["parts"].replace(",", ", ") or "--",
                      row["topic"], "*" if row["note"] else ""]
            content += macro("BankQuestion", *(tex(field) for field in fields))
        content += "\\EndQuestionTable\n"
        for row in paper["questions"]:
            if row["note"]:
                note = tex(row["note"])
                if "supplement" in row:
                    note += r" \hyperlink{supplement." + paper["id"] + ":" + row["ref"] + "}{View the data table.}"
                content += macro("SourceNote", row["ref"], note)
        for row in paper["questions"]:
            if "supplement" not in row:
                continue
            series = row["supplement"]
            values = [f"{year} & {value:.2f}" for year, value in series["observations"]]
            half = (len(values) + 1) // 2
            table = "".join(f"{left} & {right}\\\\\n"
                            for left, right in zip(values[:half], values[half:] + [" & "] * (len(values) % 2)))
            content += macro("BankSeriesSupplement", f'{paper["id"]}:{row["ref"]}',
                             tex(f'{row["ref"]} supplement. {series["title"]}'), tex(series["unit"]),
                             table, tex(f'{series["sourceNote"]} {series["methodNote"]}'))
        write(ROOT / Path(paper["table"]).with_suffix(".tex"), content)

    for subject in ("all", *SUBJECTS):
        active = [paper for paper in papers
                  if paper["year"] == 2026 and subject in ("all", paper["subject"])]
        groups = list(dict.fromkeys(paper["subject"] for paper in active))
        questions = sum(len(paper["questions"]) for paper in active)
        marks = sum(int(row["marks"]) for paper in active for row in paper["questions"])
        title = SUBJECTS.get(subject, "All mathematics subjects")
        content = comment + macro("BankCover", tex(title), len(active), questions, marks)
        for paper in active:
            summary_title = f"{paper['title']}, {paper['exam']}" if subject == "all" else paper["exam"]
            content += macro("PaperSummary", paper["id"], tex(summary_title),
                             len(paper["questions"]),
                             sum(int(row["marks"]) for row in paper["questions"]))
        content += "\\BankCoverEnd\n"
        for group in groups:
            content += macro("input", f"{group}/guides.tex")
            content += macro("input", f"{group}/official.tex")
        for paper in active:
            content += macro("input", Path(paper["table"]).with_suffix(".tex").as_posix())
        content += "\\PrintTranscriptions\n\\PrintEditorial\n"
        for paper in active:
            ranges = ",".join(f"{first}-{last}" for first, last in paper["question_pages"])
            content += macro("OfficialPages", paper["id"], paper["file"], ranges)
        write(ROOT / "tex" / f"{subject}.tex", content)


def matches_hash(path, expected):
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected


def read_transcription_file(path, record, key):
    require(matches_hash(path, record["sha256"]), f"{key}: transcription checksum differs")
    content = path.read_text(encoding="utf-8").strip()
    require(bool(content), f"{key}: empty transcription")
    figures = record.get("figures", {})
    used = set(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", content))
    require(used == figures.keys(), f"{key}: figure references differ from the manifest")
    for name, figure in figures.items():
        require(re.fullmatch(r"[a-z0-9-]+\.png", name) and figure["alt"].strip(),
                f"{key}: invalid figure name or missing alternative text")
        image = path.parent / "figures" / name
        require(matches_hash(image, figure["sha256"]), f"{key}: figure checksum differs: {name}")
    return content, figures


def read_transcriptions(papers):
    """Load reviewed question files tied to a specific official PDF edition."""
    transcriptions = {}
    for paper in papers:
        directory = TRANSCRIPTIONS / paper["id"]
        if not directory.exists():
            continue
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        require(manifest["source_sha256"] == paper["sha256"],
                f"{paper['id']}: transcription was checked against a different source PDF")
        questions = manifest["questions"]
        require(questions.keys() <= {row["ref"] for row in paper["questions"]},
                f"{paper['id']}: unknown question in transcription manifest")
        stimuli = manifest.get("stimuli", {})
        used_stimuli = {item["stimulus"] for item in questions.values() if "stimulus" in item}
        require(used_stimuli == stimuli.keys(), f"{paper['id']}: stimulus references differ from the manifest")
        shared = {}
        for name, record in stimuli.items():
            require(re.fullmatch(r"[a-z0-9-]+", name), f"{paper['id']}: invalid stimulus name {name}")
            path = directory / f"{name}.tex"
            content, figures = read_transcription_file(path, record, f"{paper['id']}:{name}")
            shared[name] = (path, content, figures)
        for row in paper["questions"]:
            ref = row["ref"]
            if ref not in questions:
                continue
            key = f"{paper['id']}:{ref}"
            record = questions[ref]
            path = directory / f"{ref}.tex"
            content, figures = read_transcription_file(path, record, key)
            question_content = content
            stimulus_path, stimulus_content = None, ""
            if "stimulus" in record:
                stimulus_path, stimulus_content, intro_figures = shared[record["stimulus"]]
                content = f"{stimulus_content}\n\n{content}"
                figures = intro_figures | figures
            transcriptions[key] = {"path": path, "stimulus_path": stimulus_path,
                                   "content": content, "figures": figures,
                                   "question_content": question_content, "stimulus_content": stimulus_content,
                                   "marks": row["marks"], "source": paper["source"],
                                   "open": row["open"], "last": row["last"]}
    return transcriptions


def obtain(papers, cache=None):
    SOURCES.mkdir(exist_ok=True)
    for paper in papers:
        target = SOURCES / paper["file"]
        expected = paper["sha256"]
        if target.is_file():
            require(matches_hash(target, expected),
                    f"{target.name}: local file differs from the pinned edition")
            continue
        if cache:
            payload = (cache / target.name).read_bytes()
        else:
            with urllib.request.urlopen(paper["source"], timeout=45) as response:
                payload = response.read()
        require(hashlib.sha256(payload).hexdigest() == expected,
                f"{target.name}: downloaded file differs from the pinned edition")
        temporary = target.with_suffix(".part")
        temporary.write_bytes(payload)
        temporary.replace(target)
        print(f"Verified {target.name}")


def verify_sources(papers):
    for paper in papers:
        path = SOURCES / paper["file"]
        require(path.is_file() and matches_hash(path, paper["sha256"]),
                f"{path.name}: missing or differs from the pinned edition")
        extracted = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True
        ).stdout
        pages = extracted.rstrip("\f").split("\f")
        require(len(pages) == paper["pdf_pages"], f"{paper['id']}: incorrect PDF page count")
        observed = []
        section = next(iter(paper["sections"]))
        for number in sorted(selected_pages(paper)):
            for line in pages[number - 1].splitlines():
                if len(paper["sections"]) > 1 and line.strip() == "Section B":
                    section = "B"
                heading = QUESTION_HEADING.fullmatch(line)
                if heading:
                    observed.append((section + heading[1], int(heading[2] or "1"), number))
        expected = [(row["ref"], int(row["marks"]), row["first"]) for row in paper["questions"]]
        require(observed == expected, f"{paper['id']}: PDF heading, section, marks or page mismatch")
        for number in sorted(selected_pages(paper)):
            if "Due to copyright restrictions" in pages[number - 1]:
                require(any(row["note"] and row["first"] <= number <= row["last"]
                            for row in paper["questions"]),
                        f"{paper['id']}: unrecorded material gap on page {number}")
        print(f"{paper['id']}: {len(observed)} questions match the official PDF")


def build(subject, local, engine, transcriptions=None):
    BUILD.mkdir(exist_ok=True)
    edition = "transcribed" if transcriptions else ("full" if local else "index")
    name = f"VCE-2026-{subject}-{edition}"
    job = BUILD / f"{name}.tex"
    body = (r"\def\BankLocal{1}" + "\n" if local else "")
    if transcriptions:
        entries = BUILD / f"{name}-entries.tex"
        write(entries, "".join(
            macro("DeclareTranscription", key, item["marks"],
                  item["path"].relative_to(ROOT).as_posix(),
                  item["path"].parent.relative_to(ROOT).as_posix(),
                  item["source"], item["open"], item["last"],
                  item["stimulus_path"].relative_to(ROOT).as_posix() if item["stimulus_path"] else "")
            for key, item in transcriptions.items()
        ))
        body += r"\def\BankTranscriptions{" + entries.relative_to(ROOT).as_posix() + "}\n"
        body += r"\def\BankTranscriptionCount{" + str(len(transcriptions)) + "}\n"
    body += macro("input", "bank.tex" if subject == "all" else f"{subject}/bank.tex")
    write(job, body)
    command = [engine, "-interaction=nonstopmode", "-halt-on-error",
               "-file-line-error", f"-output-directory={BUILD}", str(job)]
    for _ in range(2):
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            raise RuntimeError(result.stdout)
    print(BUILD / f"{name}.pdf")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "build", "verify"))
    parser.add_argument("--subject", choices=("all", *SUBJECTS), default="all")
    edition = parser.add_mutually_exclusive_group()
    edition.add_argument("--with-official-pages", action="store_true",
                         help="fetch and compile exact source pages on this computer")
    edition.add_argument("--with-transcriptions", action="store_true",
                         help="load the reviewed LaTeX question statements")
    parser.add_argument("--from-directory", type=Path, metavar="DIR",
                        help="use existing canonical PDF filenames from DIR")
    parser.add_argument("--engine", default=os.environ.get("VCE_LATEX", "pdflatex"))
    args = parser.parse_args()
    papers = read_papers()
    validate_editorial(papers)
    active = [paper for paper in papers if args.subject in ("all", paper["subject"])]
    if args.action == "build":
        active = [paper for paper in active if paper["year"] == 2026]
    transcriptions = None
    if args.with_transcriptions:
        transcriptions = read_transcriptions(active)
        require(bool(transcriptions), "No reviewed transcriptions for the selected subject")
    if args.action == "verify":
        if args.with_transcriptions:
            expected = {f"{paper['id']}:{row['ref']}"
                        for paper in active for row in paper["questions"]}
            missing = sorted(expected - transcriptions.keys())
            require(not missing, "Missing question transcriptions: " + ", ".join(missing))
        obtain(active, args.from_directory)
        verify_sources(active)
        if args.with_transcriptions:
            print(f"Verified source pins and file checksums for {len(transcriptions)} transcriptions")
    else:
        generate(papers)
        if args.action == "build":
            if args.with_official_pages:
                obtain(active, args.from_directory)
                verify_sources(active)
            build(args.subject, args.with_official_pages, args.engine, transcriptions)


if __name__ == "__main__":
    main()
