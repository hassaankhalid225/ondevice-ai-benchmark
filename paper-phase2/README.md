# paper-phase2: journal paper (self-adaptive extension)

Elsevier `elsarticle` class, aimed at the Journal of Systems and Software (JSS) or Information and
Software Technology (IST). For ACM TAAS the content can later move to `acmart`. The Phase 1 paper in
`../paper/` is frozen and is not touched.

```
main.tex              ← preamble, front matter, \input of sections, bibliography
sections/             ← one file per section (AI-drafted paragraphs are marked "% AI-draft")
tables/               ← GENERATED (never edit): phase1-macros.tex, rqa*-*.tex
figures/              ← GENERATED (never edit): rqa1-*-ratio.pdf
```

## Numbers
Every number comes from generated files:
- **Phase 1 numbers** are macros such as `\PonePreprocRatioMax`, from `tables/phase1-macros.tex`
  (`make phase1-macros`, which runs `python -m benchkit phase1-macros data/raw`).
- **Phase 2 results** come from `make phase2-analyze RECOVERY_TOL=<pre-registered>` → `tables/` and `figures/`.

Anything not yet measured is written as `\todo{...}`. Before submission, this must find nothing:
`grep -rn "\\todo" paper-phase2/sections`

## Upload to Overleaf (the co-author's project)
1. Create (or open) the Overleaf project. In Overleaf: **Menu → Compiler: pdfLaTeX**, TeX Live 2023 or newer.
2. Upload `main.tex`, the `sections/`, `tables/` and `figures/` folders (create an empty `figures/` if there are no figures yet).
3. Upload `../literature/references.bib` **next to `main.tex`** as `references.bib`. `main.tex` uses it
   automatically when it is present; locally it falls back to `../literature/references.bib`.
4. Compile. `elsarticle.cls` and `elsarticle-num.bst` are part of TeX Live, so Overleaf has them.
5. To sync changes back: download the source zip and copy `sections/*.tex` into this folder. Do not copy
   `tables/` or `figures/` back; regenerate them with `benchkit` instead, because they are never hand-edited.

## Authors
`main.tex` lists only confirmed authors. Further co-author(s) and the author order are added after
confirmation; see `docs/PROGRESS.md` → Collaboration log.

## Local build
Needs a TeX distribution with `latexmk`: run `make phase2-paper`. The skeleton was **not** compiled in the
session that created it (no TeX engine was available), so check the first Overleaf compile for warnings.
A static check (braces, environments, `\input` targets, macros, `\ref`s) passed.
