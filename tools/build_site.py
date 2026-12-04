#!/usr/bin/env python3
"""Build the static VCE exam guide catalogue and study pages."""

import argparse
import html
import json
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from bank import ROOT, editorial_groups, read_papers, read_transcriptions, require, validate_editorial
from paper_text import plain_text

SITE = ROOT / "site"
KATEX = ROOT / "node_modules" / "katex"
GITHUB = "https://github.com/adrianIam/VCE"
PUBLISHED_SITE = "https://adrianiam.github.io/VCE/"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REF = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
SECTIONS = {"A": "Section A · Multiple choice", "B": "Section B · Written response",
            "Q": "Questions"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def esc(value):
    return html.escape(str(value), quote=True)


def script_data(value, identifier):
    payload = json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")
    return f'<script type="application/json" id="{identifier}">{payload}</script>'


def https_url(value):
    parsed = urlsplit(value)
    require(parsed.scheme == "https" and parsed.hostname and not parsed.fragment,
            f"Source must be an HTTPS URL without a fragment: {value}")
    return value


def latex_macros(path):
    """Read balanced groups for the editorial macros rendered on the site."""
    source = path.read_text(encoding="utf-8")
    for match in re.finditer(r"^\s*\\(Hint|Worked|OfficialAnswer)\{", source, re.MULTILINE):
        cursor = match.end() - 1
        args = []
        for _ in range(3 if match[1] == "Worked" else 2):
            require(source[cursor] == "{", f"{path}: expected argument for {match[1]}")
            depth = 1
            first = cursor + 1
            cursor = first
            while cursor < len(source) and depth:
                character = source[cursor]
                if character == "\\" and source[cursor + 1:cursor + 2] in ("{", "}", "%", "\\"):
                    cursor += 2
                    continue
                if character == "{":
                    depth += 1
                elif character == "}":
                    depth -= 1
                cursor += 1
            require(depth == 0, f"{path}: unterminated {match[1]} argument")
            args.append(source[first:cursor - 1].strip())
        yield match[1], args


def run_markup(command, text, source):
    result = subprocess.run(command, input=text, encoding="utf-8", capture_output=True)
    require(result.returncode == 0, f"{source}: {result.stderr.strip()}")
    return result.stdout.strip()


def markup_document(text, kind, source):
    if kind == "latex":
        # Pandoc drops optional LaTeX list labels. Keep them in the item body.
        text = re.sub(r"\\item\[([^]]+)\]", r"\\item \\textbf{\1} ", text)
    reader = "latex+raw_tex" if kind == "latex" else kind
    return run_markup(["pandoc", "--from", reader, "--to", "json", "--fail-if-warnings"], text, source)


def markup(text, kind, source):
    if kind == "latex":
        # The PDF diagram has a live counterpart in the specialist study page.
        text = re.sub(r"\\begin\{center\}\s*\\setlength\{\\unitlength\}.*?"
                      r"\\end\{center\}", "", text, flags=re.DOTALL)
        text = text.replace(r"\BankCheck", r"\par\textbf{Check.} ")
    document = markup_document(text, kind, source)
    rendered = run_markup(["node", str(ROOT / "tools" / "render_math.mjs")], document, source)
    result = run_markup(["pandoc", "--from", "json", "--to", "html5", "--wrap=none", "--fail-if-warnings"],
                        rendered, source)
    if kind == "latex":
        result = re.sub(r'<ol(?: type="[^"]+")?>\s*(?=<li>\s*<p><strong>\()',
                        '<ol class="part-steps">\n', result)
    return result


def render_figures(rendered, figures, source):
    for name, alt in figures.items():
        expected = f'<img src="{name}" alt="image"'
        require(expected in rendered, f"{source}: unrendered figure {name}")
        rendered = rendered.replace(expected, f'<img src="figures/{name}" alt="{esc(alt)}"')
    return rendered


def question_html(transcription):
    rendered = markup(transcription["content"], "latex", transcription["path"])
    rendered = render_figures(rendered, {name: figure["alt"] for name, figure in
                              transcription["figures"].items()}, transcription["path"])
    rendered = re.sub(
        r"<table\b[^>]*>.*?</table>",
        lambda table: '<div class="table-scroll" role="region" aria-label="Question table" tabindex="0">'
        + table[0] + "</div>",
        rendered,
        flags=re.DOTALL,
    )
    return rendered


def load_catalogue():
    subjects = read_json(SITE / "subjects.json")
    by_subject = {subject["id"]: subject for subject in subjects}
    require(len(by_subject) == len(subjects) and all(SLUG.fullmatch(key) for key in by_subject),
            "Subject IDs must be unique URL segments")
    bank_papers = read_papers()
    validate_editorial(bank_papers)
    bank = {paper["id"]: paper for paper in bank_papers}
    transcriptions = read_transcriptions(bank_papers)
    editorial = {}
    official_answers = {}
    for directory in editorial_groups(bank_papers):
        for kind, args in latex_macros(directory / "guides.tex"):
            editorial.setdefault(args[0], {})[kind] = args[1:]
        for _, (key, answer) in latex_macros(directory / "official.tex"):
            official_answers[key] = answer
    papers = []
    archive_index = {}
    for archive_file in sorted((SITE / "archive").glob("*.json"), reverse=True):
        archive = read_json(archive_file)
        year = archive["year"]
        require(isinstance(year, int) and 1900 <= year <= 9999 and str(year) == archive_file.stem
                and year not in archive_index,
                f"Invalid or duplicate archive year in {archive_file}")
        archive_index[year] = https_url(archive["officialIndex"])
        guide_file = SITE / "guides" / f"{year}.json"
        guides = read_json(guide_file) if guide_file.is_file() else {}
        seen_guides = set()
        for entry in archive["papers"]:
            subject = by_subject[entry["subject"]]
            paper_slug = entry["id"]
            require(SLUG.fullmatch(paper_slug), f"Invalid paper ID {paper_slug}")
            base = f'subjects/{subject["id"]}/{year}/{paper_slug}'
            paper = {**entry, "subject": subject, "year": year, "route": base}
            require(not any(item["route"] == base for item in papers), f"Duplicate paper {base}")
            if "bank" in entry:
                record = bank[entry["bank"]]
                require(record["year"] == year and record["title"] == subject["name"],
                        f"Archive year or subject differs from the bank for {base}")
                paper.update(source=record["source"], exam=record["exam"], minutes=record["minutes"],
                             equipment=record["equipment"], date=record["date"])
                rows = record["questions"]
                guide_prefix = entry["bank"]
            else:
                rows = entry["questions"]
                guide_prefix = f'{subject["id"]}/{paper_slug}'
            https_url(paper["source"])
            for field in ("assessmentReport", "assessmentGuide"):
                if field in paper:
                    https_url(paper[field])
            paper["questions"] = []
            seen_refs = set()
            for row in rows:
                ref = row["ref"]
                require(REF.fullmatch(ref) and ref.casefold() not in seen_refs, f"Invalid or duplicate question {base}/{ref}")
                seen_refs.add(ref.casefold())
                key = f"{guide_prefix}:{ref}"
                question = {**row, "marks": int(row["marks"]), "route": f"{base}/{ref.lower()}",
                            "section": row.get("section", SECTIONS.get(ref[0], "Questions"))}
                require(question["marks"] > 0 and bool(question.get("topic")), f"Invalid question {key}")
                if "first" in row:
                    question.update(first=int(row["first"]), last=int(row.get("last") or row["first"]),
                                    open=int(row.get("open") or row["first"]))
                    require(0 < question["open"] <= question["first"] <= question["last"],
                            f"Invalid source pages for {key}")
                if key in transcriptions:
                    transcription = transcriptions[key]
                    question["transcription"] = transcription
                    question["prompt"] = question_html(transcription)
                if key in guides:
                    seen_guides.add(key)
                    guide = guides[key]
                    validate_guide(key, guide)
                    if "bank" in entry:
                        require(key in editorial, f"Missing LaTeX teaching text for {key}")
                        hint = markup(editorial[key]["Hint"][0], "latex", f"{key} hint")
                        worked = markup(editorial[key]["Worked"][1], "latex", f"{key} worked")
                    else:
                        hint = markup(guide["hintMarkdown"], "markdown", f"{key} hint")
                        worked = markup(guide["workedMarkdown"], "markdown", f"{key} worked")
                    require(hint and worked, f"Empty guide text for {key}")
                    question["guide"] = {**guide, "hint": hint, "worked": worked}
                    official_text = official_answers.get(key)
                    figures = guide.get("officialFigures", {})
                    if official_text is not None:
                        require(official_text and paper.get("assessmentReport"),
                                f"{key}: official solution needs text and an assessment report")
                        names = set(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}",
                                               official_text))
                        require(names == figures.keys() and not names & question.get(
                            "transcription", {}).get("figures", {}).keys(),
                            f"{key}: official solution figures must match their records and have unique names")
                        figure_dir = (ROOT / record["table"]).parent / "figures"
                        assets = {}
                        for name, alt in figures.items():
                            path = figure_dir / name
                            require(re.fullmatch(r"[a-z0-9-]+\.png", name) and alt.strip()
                                    and path.is_file(), f"{key}: invalid official solution figure {name}")
                            assets[name] = path
                        answer = markup(official_text, "latex", f"{key} official solution")
                        question["guide"]["officialSolution"] = render_figures(answer, figures, key)
                        question["officialAssets"] = assets
                    else:
                        require(not figures, f"{key}: official solution figures need an answer")
                paper["questions"].append(question)
            require(paper["questions"], f"Paper {base} has no questions")
            papers.append(paper)
        require(seen_guides == guides.keys(), f"Unknown guide IDs for {year}: {guides.keys() - seen_guides}")
    require(papers, "Expected at least one archived paper")
    return subjects, papers, archive_index


def validate_guide(key, guide):
    check = guide["check"]
    activity = guide["activity"]
    for item in (check, activity):
        if "options" in item:
            require(0 <= item["answer"] < len(item["options"]), f"Invalid choice answer for {key}")
    require("value" in check or "options" in check, f"Missing checkpoint answer for {key}")
    for field in ("officialAnswer", "markingScheme"):
        if field in guide:
            https_url(guide[field])
    kind = activity["kind"]
    require(kind in {"choice", "median", "tangent", "lights", "percentage"}, f"Unknown activity for {key}")
    if kind == "choice":
        require(bool(activity.get("options")), f"Missing activity options for {key}")
    else:
        require(activity["min"] <= activity["start"] <= activity["max"] and activity["step"] > 0,
                f"Invalid activity range for {key}")


def link(current, target="", anchor=None):
    relative = posixpath.relpath(target or ".", current or ".")
    return (f"{relative}/" if relative != "." else "./") + (f"#{anchor}" if anchor else "")


def home_href(current):
    return link(current)


def source(paper, question=None):
    return paper["source"] + (f'#page={question["open"]}' if question and "open" in question else "")


def assessment_links(paper):
    return [f'<a href="{esc(paper[field])}" target="_blank" rel="noopener">{label}</a>'
            for field, label in (("assessmentReport", "VCAA external assessment report (Word)"),
                                 ("assessmentGuide", "VCAA assessment guide (Word)"))
            if field in paper]


def source_pages(question):
    if "open" not in question:
        return ""
    first, last = question["open"], question["last"]
    return f"p. {first}" if first == last else f"pp. {first}–{last}"


def count_guides(papers):
    return sum("guide" in q for p in papers for q in p["questions"])


def count_questions(papers):
    return sum(len(p["questions"]) for p in papers)


def wording(count, singular):
    return f"{count} {singular}{'' if count == 1 else 's'}"


def crumbs(current, entries):
    items = [f'<li><a href="{home_href(current)}">Catalogue</a></li>']
    items.extend(f'<li><a href="{link(current, route)}">{esc(label)}</a></li>' if route is not None
                 else f'<li aria-current="page">{esc(label)}</li>' for label, route in entries)
    return '<nav class="crumbs" aria-label="Breadcrumb"><ol>' + "".join(items) + "</ol></nav>"


def subject_route(subject):
    return f'subjects/{subject["id"]}'


def subject_mark(subject):
    return f'<span class="subject-mark theme-{esc(subject["theme"])}" aria-hidden="true">{esc(subject["symbol"])}</span>'


def shell(route, title, body, latest, page_class="", active="catalogue"):
    def nav(label, key, target):
        current = ' aria-current="page"' if active == key else ""
        return f'<a href="{link(route, target)}"{current}>{label}</a>'
    math_css = (f'<link rel="stylesheet" href="{link(route, "assets")}katex/katex.min.css">\n'
                if 'class="katex"' in body else "")
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Practise past VCE questions with original interactive guides, hints and worked solutions.">
<title>{esc(title)} · VCE Exam Guides</title>
<link rel="icon" type="image/svg+xml" href="{link(route, "assets")}vce-logo.svg">
{math_css}<link rel="stylesheet" href="{link(route, "assets")}site.css">
<script src="{link(route, "assets")}site.js" defer></script>
</head>
<body class="{page_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap header-inner">
    <a class="brand" href="{home_href(route)}"><img class="brand-mark" src="{link(route, "assets")}vce-logo.svg" width="40" height="40" alt=""><span>VCE Exam Guides</span></a>
    <nav class="main-nav" aria-label="Main navigation">
      {nav("Catalogue", "catalogue", "")}
      {nav("How to study", "study", "how-to-study")}
      {nav("Sources", "sources", "sources")}
    </nav>
    <span class="archive-year">{latest} archive</span>
  </div>
</header>
<main id="main">{body}</main>
<footer class="site-foot">
  <div class="wrap footer-inner">
    <span>VCE Exam Guides <span class="footer-sep">·</span> Independent study companion</span>
    <a href="{link(route, "sources")}">Sources and attribution</a>
    <a href="{GITHUB}">Project repository</a>
  </div>
</footer>
</body>
</html>'''


def guide_link(current, paper, question):
    if "guide" in question or "prompt" in question:
        return link(current, question["route"])
    return link(current, paper["route"], question["ref"].lower())


def search_payload(papers):
    return [{"subject": p["subject"]["name"], "year": p["year"], "paper": p["label"],
             "ref": q["ref"], "topic": q["topic"], "guide": "guide" in q, "transcribed": "prompt" in q,
             "url": guide_link("", p, q)}
            for p in papers for q in p["questions"]]


def paper_card(current, paper):
    guides = count_guides([paper])
    return f'''<article class="paper-card">
<div class="paper-card-top"><h3><a href="{link(current, paper["route"])}">{esc(paper["label"])}</a></h3><span class="pill">{paper["year"]}</span></div>
<p>{esc(paper.get("equipment", ""))}</p>
<div class="paper-meta">{wording(len(paper["questions"]), "question")} <span>·</span> {wording(guides, "guide")}</div>
<a class="text-link" href="{link(current, paper["route"])}">Browse questions</a>
</article>'''


def home(subjects, papers, latest):
    cards = []
    for subject in subjects:
        items = [p for p in papers if p["subject"] == subject]
        if not items:
            continue
        years = sorted({p["year"] for p in items}, reverse=True)
        newest = [p for p in items if p["year"] == years[0]]
        quick = "".join(f'<a href="{link("", p["route"])}">{esc(p["label"])}</a>' for p in newest)
        cards.append(f'''<article class="subject-card" data-group="{esc(subject["group"])}">
{subject_mark(subject)}
<h3><a href="{link("", subject_route(subject))}">{esc(subject["name"])}</a></h3>
<p>{esc(subject["description"])}</p>
<div class="subject-count">{wording(count_questions(items), "question")} <span>·</span> {wording(count_guides(items), "interactive guide")}</div>
<div class="quick-links" aria-label="{years[0]} papers">{quick}</div>
</article>''')
    featured = []
    for subject in subjects:
        candidates = [(p, q) for p in papers if p["subject"] == subject
                      for q in p["questions"] if "guide" in q]
        if not candidates:
            continue
        paper, question = next(((p, q) for p, q in candidates if q["guide"]["activity"]["kind"] != "choice"),
                               candidates[0])
        featured.append(f'''<a class="featured-card" href="{link("", question["route"])}">
<span class="eyebrow">{esc(subject["name"])} · {paper["year"]} · {esc(paper["label"])} · {esc(question["ref"])}</span>
<strong>{esc(question["topic"])}</strong>
<span>{esc(question["guide"]["activity"]["title"])}</span></a>''')
    groups = sorted({s["group"] for s in subjects})
    group_filter = "" if len(groups) < 2 else '''<label class="filter-label">Learning area
<select id="group-filter"><option value="">All learning areas</option>''' + "".join(
        f'<option>{esc(group)}</option>' for group in groups) + "</select></label>"
    tangent_route = next((q["route"] for p in papers for q in p["questions"]
                          if q.get("guide", {}).get("activity", {}).get("kind") == "tangent"), None)
    visual = f'''<figure class="hero-visual">
<div class="hero-plot-title"><span>Mathematical Methods</span><span>Functions &amp; calculus</span></div>
<canvas data-hero-graph role="img" aria-label="The curve y equals x squared and its tangent at x equals one."></canvas>
<figcaption><span><i class="legend-line"></i> y = x²</span><span><i class="legend-line tangent"></i> Tangent at x = 1</span>
<a href="{link("", tangent_route, "activity")}">Explore activity</a></figcaption>
</figure>''' if tangent_route else ""
    year_options = "".join(f'<option>{year}</option>' for year in sorted({p["year"] for p in papers}, reverse=True))
    body = f'''
<section class="hero-band"><div class="wrap hero">
  <div class="hero-copy"><p class="eyebrow">{latest} pilot</p>
  <h1>VCE past exam guides</h1>
  <p class="lede">Try a past exam question, get a hint when you need one, and check your reasoning with a worked solution.</p>
  <a class="button primary" href="#subjects">Browse subjects</a>
  </div>{visual}
</div></section>
<div class="wrap">
  <div class="stats" aria-label="Archive counts">
     <div><strong>{len(cards)}</strong><span>Subjects</span></div>
     <div><strong>{len(papers)}</strong><span>Official papers</span></div>
     <div><strong>{count_questions(papers)}</strong><span>Indexed questions</span></div>
     <div><strong>{count_guides(papers)}</strong><span>Interactive guides</span></div>
  </div>
  <section class="home-section" id="subjects">
    <div class="section-heading"><div><h2>Browse by subject</h2><p>Select a subject to explore its years and papers.</p></div>{group_filter}</div>
    <div class="subject-grid">{"".join(cards)}</div>
  </section>
  <section class="home-section search-section" id="search" data-question-search>
    <div><h2>Find a question</h2><p>Search by topic, subject or question reference.</p></div>
    <form class="search-fields" role="search">
      <label class="search-input"><span class="sr-only">Search questions</span><input type="search" id="question-search" placeholder="e.g. vectors or B4" autocomplete="off"></label>
      <label><span class="sr-only">Exam year</span><select id="search-year"><option value="">All years</option>{year_options}</select></label>
      <label class="check-filter"><input type="checkbox" id="search-guides"> Guides only</label>
    </form>
    <p class="muted search-status" id="search-status" role="status"></p>
    <ol class="search-results" id="search-results" hidden></ol>
    <button class="button secondary" type="button" id="search-more" hidden>Show more results</button>
    {script_data(search_payload(papers), "question-index")}
  </section>
  <section class="home-section featured-section">
     <div class="section-heading"><div><h2>Try an interactive guide</h2><p>Start with a question and try the related activity.</p></div></div>
     <div class="featured-grid">{"".join(featured)}</div>
  </section>
</div>'''
    return shell("", "Catalogue", body, latest, "home-page")


def subject_page(subject, papers, latest):
    route = subject_route(subject)
    years = sorted({p["year"] for p in papers}, reverse=True)
    items = []
    for year in years:
        group = [p for p in papers if p["year"] == year]
        items.append(f'''<a class="year-card" href="{link(route, f"{route}/{year}")}">
<strong>{year}</strong><span>{wording(len(group), "paper")} · {wording(count_guides(group), "guide")}</span></a>''')
    body = f'''<div class="wrap inner-page">
{crumbs(route, [(subject["name"], None)])}
<header class="page-intro">{subject_mark(subject)}<h1>{esc(subject["name"])}</h1><p>{esc(subject["description"])}</p></header>
<section class="page-section"><h2>Exam years</h2><div class="year-cards">{"".join(items)}</div></section>
<section class="page-section"><h2>{years[0]} papers</h2>
<div class="paper-grid">{"".join(paper_card(route, p) for p in papers if p["year"] == years[0])}</div></section>
</div>'''
    return shell(route, subject["name"], body, latest)


def year_page(subject, year, papers, years, latest):
    subject_base = subject_route(subject)
    route = f"{subject_base}/{year}"
    choices = []
    for other in years:
        current = ' aria-current="page"' if other == year else ""
        choices.append(f'<a class="pill" href="{link(route, f"{subject_base}/{other}")}"{current}>{other}</a>')
    body = f'''<div class="wrap inner-page">
{crumbs(route, [(subject["name"], subject_base), (year, None)])}
<header class="page-intro">{subject_mark(subject)}<h1>{esc(subject["name"])} <span class="title-year">{year}</span></h1>
<p>{wording(count_questions(papers), "question")} across {wording(len(papers), "paper")}.</p>
<nav aria-label="Exam years" class="year-tabs">{"".join(choices)}</nav></header>
<section class="page-section"><h2>Exam papers</h2><div class="paper-grid">{"".join(paper_card(route, p) for p in papers)}</div></section>
</div>'''
    return shell(route, f'{subject["name"]} {year}', body, latest)


def paper_crumbs(paper):
    subject = paper["subject"]
    base = subject_route(subject)
    return [(subject["name"], base), (paper["year"], f'{base}/{paper["year"]}')]


def paper_clipboard_text(paper):
    title = f'{paper["year"]} VCE {paper["subject"]["name"]} {paper["exam"]}'
    parts = [title, f"Official paper: {source(paper)}"]
    included_stimuli = set()
    section = None
    for question in paper["questions"]:
        transcription = question["transcription"]

        def figure_text(name):
            figure = transcription["figures"][name]
            url = f'{PUBLISHED_SITE}{question["route"]}/figures/{name}'
            return f'[Figure: {figure["alt"]} See {url}]'

        ref = question["ref"]
        if ref[0] in {"A", "B"} and ref[0] != section:
            section = ref[0]
            parts.append(f"Section {section}")

        stimulus = transcription["stimulus_path"]
        if stimulus and stimulus not in included_stimuli:
            document = markup_document(transcription["stimulus_content"], "latex", stimulus)
            parts.append(plain_text(json.loads(document), figure_text, stimulus))
            included_stimuli.add(stimulus)

        parts.append(f'Question {ref[1:]} ({wording(question["marks"], "mark")})')
        path = transcription["path"]
        document = markup_document(transcription["question_content"], "latex", path)
        parts.append(plain_text(json.loads(document), figure_text, path))
    return "\n\n".join(parts) + "\n"


def paper_page(paper, latest, clipboard_text=None):
    route = paper["route"]
    transcribed = sum("prompt" in question for question in paper["questions"])
    sections = {}
    for question in paper["questions"]:
        sections.setdefault(question["section"], []).append(question)
    tables = []
    for i, (heading, questions) in enumerate(sections.items()):
        rows = []
        for q in questions:
            code = q["ref"].lower()
            guide = "guide" in q
            question_link = link(route, q["route"])
            topic = f'<a href="{question_link}">{esc(q["topic"])}</a>' if guide or "prompt" in q else esc(q["topic"])
            if guide:
                badge = f'<a class="pill available" href="{question_link}">Open guide</a>'
            elif "prompt" in q:
                badge = f'<a class="pill" href="{question_link}">Read question</a>'
            else:
                badge = '<span class="muted">Paper only</span>'
            note = f'<div class="source-note">{esc(q["note"])}</div>' if q.get("note") else ""
            rows.append(f'''<tr id="{code}" data-question data-guide="{str(guide).lower()}" data-query="{esc(q["ref"] + " " + q["topic"])}">
<th scope="row">{esc(q["ref"])}</th><td>{topic}{note}</td><td>{q["marks"]}</td>
<td><a href="{esc(source(paper, q))}" target="_blank" rel="noopener" aria-label="{esc(q["ref"])} in official PDF">{source_pages(q) or "PDF"}</a></td>
<td>{badge}</td></tr>''')
        tables.append(f'''<section class="paper-section" data-question-section aria-labelledby="section-{i}">
<h2 id="section-{i}">{esc(heading)}</h2><div class="table-scroll" tabindex="0" aria-label="{esc(heading)} table">
<table><thead><tr><th>Ref.</th><th>Question topic</th><th>Marks</th><th>Official PDF</th><th>Study</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div></section>''')
    metadata = " · ".join(filter(None, [paper.get("date"),
                                       f'{paper["minutes"]} min writing' if paper.get("minutes") else "",
                                       paper.get("equipment")]))
    buttons = f'<a class="button secondary" href="{esc(source(paper))}" target="_blank" rel="noopener">Open official paper</a>'
    payload = ""
    if clipboard_text:
        buttons = f'''<div>
<div class="paper-actions">{buttons}
<button type="button" class="button secondary" id="copy-paper" hidden>Copy all questions</button></div>
<div class="muted" id="copy-paper-status" role="status"></div></div>'''
        payload = script_data(clipboard_text, "paper-clipboard-text")
    body = f'''<div class="wrap inner-page">
{crumbs(route, [*paper_crumbs(paper), (paper["label"], None)])}
<header class="page-intro with-action">
<div><p class="eyebrow">{esc(paper["subject"]["name"])} · {paper["year"]}</p>
<h1>{esc(paper["label"])}</h1><p>{esc(metadata)}</p></div>
{buttons}
</header>
<div class="paper-filter">
<label><span class="sr-only">Filter this paper</span><input id="paper-filter" type="search" placeholder="Filter by topic or question…"></label>
<label class="check-filter"><input type="checkbox" id="paper-guides"> Guides only</label>
<span class="muted" id="paper-count" role="status">{wording(len(paper["questions"]), "question")} · {wording(count_guides([paper]), "guide")}</span>
{f'<span class="muted">{wording(transcribed, "transcription")}</span>' if transcribed else ''}
</div>
{"".join(tables)}
<p id="paper-empty" hidden>No questions match those filters.</p>
</div>{payload}'''
    return shell(route, f'{paper["subject"]["name"]} {paper["year"]} {paper["label"]}', body, latest)


def choice_buttons(options, name):
    return "".join(f'<label class="choice"><input type="radio" name="{name}" value="{i}"><span>{esc(option)}</span></label>'
                   for i, option in enumerate(options))


def activity_markup(activity):
    if activity["kind"] == "choice":
        controls = f'''<form data-variation>
<fieldset><legend class="sr-only">Choose one result</legend>{choice_buttons(activity["options"], "variation")}</fieldset>
<button type="submit" class="button secondary">Compare answer</button>
<p class="feedback" data-variation-feedback role="status"></p></form>'''
    else:
        canvas = ""
        if activity["kind"] in {"tangent", "lights"}:
            description = "Curve and tangent" if activity["kind"] == "tangent" else "Projected vectors and the three moving lights"
            canvas = f'<canvas class="lab-canvas" data-lab-graph role="img" aria-label="{description}"></canvas>'
        controls = f'''<label class="slider-label" for="activity-slider">{esc(activity["label"])}
<output for="activity-slider" id="activity-value">{activity["start"]}</output></label>
<input id="activity-slider" type="range" min="{activity["min"]}" max="{activity["max"]}"
 step="{activity["step"]}" value="{activity["start"]}">
{canvas}<div id="activity-output" class="activity-output" role="status" aria-live="polite"></div>'''
    return f'''<details class="activity-panel" id="activity-details">
<summary>{esc(activity["title"])}</summary>
<div class="details-content"><p>{esc(activity["prompt"])}</p>{controls}</div></details>'''


def series_table(series):
    rows = "".join(f'<tr><th scope="row">{year}</th><td>{value:.2f}</td></tr>'
                   for year, value in series["observations"])
    title = esc(series["title"])
    unit = esc(series["unit"])
    return f'''<details class="series-data"><summary>Show estimated attendance values</summary>
<p class="muted series-source">{esc(series["sourceNote"])} {esc(series["methodNote"])}</p>
<div class="table-scroll"><table><caption class="sr-only">{title}</caption>
<thead><tr><th scope="col">Year</th><th scope="col">{unit.capitalize()}</th></tr></thead>
<tbody>{rows}</tbody></table></div></details>'''


def question_card(paper, question):
    official = f'<a href="{esc(source(paper, question))}" target="_blank" rel="noopener">Open the official question PDF ({source_pages(question) or question["ref"]})</a>'
    if "prompt" in question:
        text = f'<div class="question-content">{question["prompt"]}</div>'
        credit = f'© Victorian Curriculum and Assessment Authority. {official}'
    else:
        text = f'<p>{official}</p>'
        credit = "The LaTeX transcription for this question is pending."
    note = f'<p class="muted source-note">{esc(question["note"])}</p>' if question.get("note") else ""
    supplement = series_table(question["supplement"]) if "supplement" in question else ""
    return f'''<section class="guide-card guide-question" id="question"><h2>Question</h2>
{text}{note}{supplement}<p class="muted question-credit">{credit}</p></section>'''


def question_page(paper, question, latest):
    route, ref = question["route"], question["ref"]
    body = f'''<div class="wrap inner-page">
{crumbs(route, [*paper_crumbs(paper), (paper["label"], paper["route"]), (ref, None)])}
<header class="page-intro guide-intro">
<p class="eyebrow">{esc(paper["label"])} · {esc(ref)} · {wording(question["marks"], "mark")}</p>
<h1>{esc(question["topic"])}</h1></header>
{question_card(paper, question)}
<p class="muted official-status">Official answer pending · Official marking scheme pending</p></div>'''
    return shell(route, f'{question["topic"]} · {paper["year"]} {ref}', body, latest)


def guide_page(paper, question, latest):
    guide = question["guide"]
    focus = f'<p>{esc(guide["focus"])}</p>' if guide.get("focus") else ""
    route = question["route"]
    ref = question["ref"]
    check = guide["check"]
    if "options" in check:
        inputs = f'''<fieldset><legend>{esc(check["prompt"])}</legend>{choice_buttons(check["options"], "checkpoint")}</fieldset>'''
    else:
        inputs = f'''<label for="checkpoint">{esc(check["prompt"])}</label>
<input id="checkpoint" name="checkpoint" type="text" inputmode="text" autocomplete="off" placeholder="Enter a number">'''
    config = {"key": route, "check": check, "activity": guide["activity"]}
    official = []
    for field, label in (("officialAnswer", "Official answer"), ("markingScheme", "Official marking scheme")):
        if field in guide:
            official.append(f'<a href="{esc(guide[field])}" target="_blank" rel="noopener">{label}</a>')
        else:
            official.append(f"{label} pending")
    official_status = f'<p class="muted official-status">{" · ".join(official)}</p>'
    official_section = ""
    official_nav = ""
    if "officialSolution" in guide:
        official_status = ""
        official_nav = '<a href="#official-solutions">Official solutions</a>'
        official_section = f'''<section class="guide-card" id="official-solutions"><h2>Official solutions</h2>
<details><summary>Show VCAA sample answers</summary><div class="details-content worked-content">
<p>Sample answers adapted from the VCAA external assessment report for this paper.</p>
{guide["officialSolution"]}
</div></details>
<p class="muted official-status">{" · ".join(assessment_links(paper))}</p></section>
'''
    body = f'''<div class="wrap inner-page">
{crumbs(route, [*paper_crumbs(paper), (paper["label"], paper["route"]), (ref, None)])}
<header class="page-intro guide-intro">
<p class="eyebrow">{esc(paper["label"])} · {esc(ref)} · {wording(question["marks"], "mark")}</p>
<h1>{esc(question["topic"])}</h1>{focus}
</header>
<div class="guide-layout">
{question_card(paper, question)}
<aside class="guide-sidebar" aria-label="Study controls">
<div class="guide-sidebar-inner">
<div class="mode" role="group" aria-label="Study mode"><button type="button" data-mode="practice" aria-pressed="true">Practice</button><button type="button" data-mode="learn" aria-pressed="false">Learn</button></div>
<p id="mode-description" class="muted">Reveal hints or worked reasoning when you need them.</p>
<nav aria-label="On this guide"><a href="#question">Question</a><a href="#attempt">Your attempt</a><a href="#hints">Hints</a><a href="#reasoning">Worked solution</a>{official_nav}<a href="#activity">Related activity</a></nav>
<button class="plain-button" id="reset-attempt" type="button">Reset this attempt</button>
</div></aside>
<div class="guide-main">
<section class="guide-card" id="attempt"><h2>Your attempt</h2>
<label for="attempt-draft" class="sr-only">Write your attempt</label>
<textarea id="attempt-draft" rows="4" placeholder="Write down your approach, calculations or questions…"></textarea>
<p class="muted draft-status" id="draft-status" role="status">Attempts are saved on this device.</p>
<form data-checkpoint class="checkpoint"><h3>Check a step</h3>
{inputs}<button type="submit" class="button primary">Check answer</button>
<p class="feedback" data-checkpoint-feedback role="status"></p></form>
</section>
<section class="guide-card" id="hints"><div class="card-heading"><h2>Hints</h2><p class="muted" id="hint-count" role="status">0 of 2 revealed</p></div>
<ol class="hints"><li hidden>{guide["hint"]}</li><li hidden><p>{esc(guide["nextHint"])}</p></li></ol>
<button class="button secondary" id="reveal-hint" type="button">Reveal first hint</button></section>
<section class="guide-card" id="reasoning"><h2>Worked solution</h2>
<details id="worked"><summary>Show worked reasoning</summary><div class="details-content worked-content">{guide["worked"]}</div></details>
{official_status}</section>
{official_section}<section class="guide-card" id="activity"><h2>Related activity</h2>{activity_markup(guide["activity"])}</section>
<section class="guide-card completion">
<div><h2>Practice progress</h2><p id="completion-status" class="muted" role="status">This question is still in progress.</p></div>
<button class="button secondary" type="button" id="mark-practised" aria-pressed="false">Mark as practised</button>
</section>
<noscript><p>Enable JavaScript to use the checkpoints, hints and activities. The question and worked solution are available above.</p></noscript>
</div></div></div>{script_data(config, "guide-config")}'''
    return shell(route, f'{question["topic"]} · {paper["year"]} {ref}', body, latest, "guide-page")


def study_page(latest):
    route = "how-to-study"
    body = f'''<div class="wrap inner-page">
{crumbs(route, [("How to study", None)])}
<header class="page-intro"><h1>How to study</h1><p>Start with the question at the top of each interactive guide.</p></header>
<ol class="instruction-list">
<li><h2>Try the exam question</h2><p>Choose a subject, year and paper, then open a guide and try the question before revealing hints.</p></li>
<li><h2>Check a step</h2><p>Enter a checkpoint answer for immediate feedback. Reveal one hint at a time when you get stuck.</p></li>
<li><h2>Review the reasoning</h2><p>Open the worked solution or switch to Learn to see the reasoning. Use the related activity to test the method in another case.</p></li>
<li><h2>Keep track</h2><p>Mark questions as practised. Your drafts and progress are stored in your current browser.</p></li>
</ol></div>'''
    return shell(route, "How to study", body, latest, active="study")


def sources_page(papers, indexes, latest):
    route = "sources"
    groups = []
    for year, index in sorted(indexes.items(), reverse=True):
        rows = []
        for p in papers:
            if p["year"] == year:
                paper_link = (f'<a href="{esc(source(p))}" target="_blank" rel="noopener">'
                              f'{esc(p["subject"]["name"])} · {esc(p["label"])}</a>')
                rows.append(f'<li>{" · ".join([paper_link, *assessment_links(p)])}</li>')
        groups.append(f'<section class="page-section"><h2>{year}</h2><p><a href="{esc(index)}">'
                      f'Official examination listing</a></p><ul class="source-list">{"".join(rows)}</ul></section>')
    body = f'''<div class="wrap inner-page">
{crumbs(route, [("Sources", None)])}
<header class="page-intro"><h1>Sources and attribution</h1>
<p>The Victorian Curriculum and Assessment Authority owns the original exam papers and assessment materials. The study guides provide independent hints, activities and worked solutions.</p></header>
{"".join(groups)}</div>'''
    return shell(route, "Sources and attribution", body, latest, active="sources")


def write_page(output, route, body):
    destination = output / route / "index.html"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(body, encoding="utf-8")


def build(output):
    require(KATEX.is_dir(), "KaTeX is missing. Run npm ci before building the guide.")
    subjects, papers, indexes = load_catalogue()
    latest = max(indexes)
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SITE / "assets", output / "assets", dirs_exist_ok=True)
    math_assets = output / "assets" / "katex"
    shutil.copytree(KATEX / "dist" / "fonts", math_assets / "fonts", dirs_exist_ok=True)
    shutil.copy2(KATEX / "dist" / "katex.min.css", math_assets)
    shutil.copy2(KATEX / "LICENSE", math_assets)
    write_page(output, "", home(subjects, papers, latest))
    write_page(output, "how-to-study", study_page(latest))
    write_page(output, "sources", sources_page(papers, indexes, latest))
    for subject in subjects:
        items = [p for p in papers if p["subject"] == subject]
        if not items:
            continue
        years = sorted({p["year"] for p in items}, reverse=True)
        base = subject_route(subject)
        write_page(output, base, subject_page(subject, items, latest))
        for year in years:
            write_page(output, f"{base}/{year}", year_page(subject, year,
                       [p for p in items if p["year"] == year], years, latest))
    for paper in papers:
        clipboard_text = (paper_clipboard_text(paper)
                          if "bank" in paper
                          and all("transcription" in question for question in paper["questions"])
                          else None)
        write_page(output, paper["route"], paper_page(paper, latest, clipboard_text))
        for question in paper["questions"]:
            if "guide" in question:
                write_page(output, question["route"], guide_page(paper, question, latest))
            elif "prompt" in question:
                write_page(output, question["route"], question_page(paper, question, latest))
            figures = question.get("officialAssets", {}).copy()
            if "transcription" in question:
                transcription = question["transcription"]
                figures.update({name: transcription["path"].parent / "figures" / name
                                for name in transcription["figures"]})
            if figures:
                assets = output / question["route"] / "figures"
                assets.mkdir(parents=True, exist_ok=True)
                for name, path in figures.items():
                    shutil.copy2(path, assets / name)
    transcribed = sum("prompt" in question for paper in papers for question in paper["questions"])
    print(f"Built {len(papers)} papers, {count_questions(papers)} questions, "
          f"{transcribed} transcriptions and {count_guides(papers)} guides in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    build(args.output.resolve())
