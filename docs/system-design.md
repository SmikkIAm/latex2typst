# latex2typst: System Design

Nov 30, 2026 · Oleksandr Lypiatskyi

## Goal and scope

latex2typst is a Python CLI and library that turns a `.tex` file into a readable `.typ` file with the same logical structure and meaning. It is a source-to-source compiler: four stages, three trees, one intermediate representation in the middle.

**Logical, not visual.** The output must mean the same thing as the input: same headings and numbering, same emphasis, lists, tables, formulas and references. It does not try to reproduce LaTeX's page layout. Typst's own defaults for paper, fonts and spacing are kept, and layout commands such as `geometry` or `\setlength` are ignored with a warning.

| Feature | LaTeX input covered |
| --- | --- |
| Sections | `\section`, `\subsection`, `\subsubsection`, numbered and starred |
| Text styles | bold, italic and `\emph`, underline, monospace, small caps, strike-through, superscript and subscript text |
| References | `\label`, `\ref`, `\eqref` |
| Lists | `itemize`, `enumerate`, `description`, nested to any depth |
| Tables | `tabular` with column specs, `\hline`, `\multicolumn`, `\multirow`, the `table` float with `\caption` |
| Math | inline and display math, `equation`, `align`, matrices, symbols, fractions, roots, scripts, delimiters |
| Citations | `\cite{key}` only; the bibliography itself stays with the user |

**Out of scope:** figures and `\includegraphics` (a warning and a placeholder comment), building a bibliography, the title block, links, footnotes, custom document classes, TikZ, macro expansion (`\newcommand`), and visual layout.

## Architecture

Four stages pass three trees from left to right, and the IR in the middle is the only tree both halves share.

```mermaid
flowchart LR
    tex[".tex source<br/><i>input file</i>"]
    ast["LaTeX AST<br/><i>what was typed</i>"]
    ir["IR<br/><i>what it means</i>"]
    tree["Typst tree<br/><i>Typst syntax</i>"]
    typ[".typ output<br/><i>readable Typst</i>"]

    tex -- "1 · Parse (latex/)<br/>pylatexenc + AST adapter<br/>+ own math parser" --> ast
    ast -- "2 · To IR (to_ir/)<br/>meaning rules" --> ir
    ir -- "3 · To Typst (to_typst/)<br/>syntax choices" --> tree
    tree -- "4 · Print (typst/)<br/>escaping, output layout" --> typ

    subgraph latex_side["knows LaTeX, never Typst syntax"]
        tex
        ast
    end
    subgraph typst_side["knows Typst, never LaTeX"]
        tree
        typ
    end

    style ir stroke-width:3px
```

`diagnostics.py` runs alongside every stage: each one reports warnings with the line in the `.tex` file.

Stages 1 and 2 can be built and tested without any Typst knowledge, stages 3 and 4 without any LaTeX knowledge. A different backend, such as Markdown or HTML, could reuse stages 1 and 2 unchanged.

## Stage by stage

Each stage has one input tree and one output tree. Stages 1 and 2 know LaTeX but never Typst syntax; stages 3 and 4 know Typst but never LaTeX. Only the IR and the diagnostics are shared.

| Stage | Module | Input → output | Owns | Must not know |
| --- | --- | --- | --- | --- |
| 1 · Parse | `latex/` | source text → LaTeX AST | syntax, argument signatures, syntax errors with positions | meaning, Typst |
| 2 · To IR | `to_ir/` | LaTeX AST → IR | what each LaTeX construct means | Typst syntax |
| 3 · To Typst | `to_typst/` | IR → Typst tree | which Typst construct expresses each IR node | LaTeX |
| 4 · Print | `typst/` | Typst tree → text | escaping and layout of the output text | IR, LaTeX |
| shared | `ir/`, `diagnostics.py` | — | the document vocabulary; warnings with source positions | LaTeX, Typst |

**The three trees.** The LaTeX AST records what was written: `\textbf{x}` and `\section{x}` are both just a `Command`. The IR records what it means, modelled loosely on the Pandoc AST: `\textbf{x}` and `{\bf x}` both become `Styled(bold)`, so later stages handle one case instead of several. The Typst tree records how it will be written: `*x*` and `#strong[x]` are different nodes, chosen once in stage 3.

**Parsing: a library for structure, our own parser for math.** LaTeX has no fixed grammar, so the generic part is delegated to the pylatexenc library. It splits the source into commands, arguments, groups, environments, comments and math regions. A small adapter converts its nodes into our LaTeX AST, so nothing after stage 1 depends on the library. Argument signatures live in one table (`specs.py`, e.g. `"section": "*[{"`), and a command not in the table takes no arguments, as in TeX.

Inside math, pylatexenc returns flat characters and macros: `x^{2}_i` is just text. We write our own math parser, a recursive-descent parser over that token stream. It builds the expression tree: scripts and their bases, `\frac` and `\sqrt`, `\left … \right` pairs, matrix and `align` rows split at `&` and `\\`.

A table's column spec, such as `{l|c|p{3cm}}`, is a small language of its own. `parse_columns` in `latex/columns.py` turns it into one `Column` per column (alignment, width, vertical rules) with repetitions like `*{3}{c}` expanded. Stage 2 calls it for the argument of `tabular` and for the second argument of `\multicolumn`, so it never reads the spec's letters itself.

**Adding a feature touches one file per stage.** Stage 2 dispatches through a registry (command name → handler) and stage 3 on the IR node type, with one module per feature in each (`sections.py`, then `styles.py`, `lists.py`, `tables.py`, `math.py`, `refs.py`). A command with no handler becomes `Unsupported`.

## Feature mapping

Each in-scope feature has one row: the LaTeX input, the IR node it means, and the Typst output. A row counts as done when all three are implemented and the output compiles in Typst.

| Feature | LaTeX | IR | Typst |
| --- | --- | --- | --- |
| Section | `\section{Intro}` | `Heading(1, numbered)` | `= Intro` + one `#set heading(numbering: "1.")` |
| Starred section | `\section*{Intro}` | `Heading(1, unnumbered)` | `#heading(numbering: none)[Intro]` |
| Label, reference | `\label{sec:a}`, `\ref{sec:a}`, `\eqref{eq:1}` | `label` on the node, `Ref` | `<sec:a>`, `@sec:a` |
| Bold, italic | `\textbf{x}`, `\textit{x}`, `\emph{x}` | `Styled(bold / italic)` | `*x*`, `_x_` |
| Other styles | `\underline`, `\texttt`, `\textsc`, `\sout`, `\textsuperscript` | `Styled(...)` | `#underline[x]`, `` `x` ``, `#smallcaps[x]`, `#strike[x]`, `#super[x]` |
| Bullet list | `itemize`, `\item` | `List(bullet)` | `- item` |
| Numbered list | `enumerate` | `List(ordered)` | `+ item` |
| Description list | `description`, `\item[Term]` | `ListItem(term)` | `/ Term: text` |
| Table | `tabular{lcr}`, `&`, `\\`, `\hline` | `Table(columns, rows)` | `#table(columns: 3, align: (left, center, right), stroke: none, …)` + `table.hline()` |
| Cell spans | `\multicolumn`, `\multirow` | `Cell(colspan, rowspan)` | `table.cell(colspan: 2)[x]` |
| Table float | `table` + `\caption` + `\label` | `Table(caption, label)` | `#figure(table(…), caption: […]) <tab:x>` |
| Inline, display math | `$x^2$`, `\[ … \]`, `equation` | `InlineMath`, `MathBlock` | `$x^2$`, `$ x $` |
| Aligned math | `align`, `&`, `\\` | `MathBlock(rows)` | `$ a &= b \ c &= d $` |
| Math structure | `\frac{a}{b}`, `\sqrt[n]{x}`, `x_{ij}^{2}`, `\left( … \right)`, `pmatrix` | `MFrac`, `MRoot`, `MScript`, `MFenced`, `MMatrix` | `frac(a, b)`, `root(n, x)`, `x_(i j)^2`, `lr(( … ))`, `mat(delim: "(", …)` |
| Symbols | `\alpha`, `\leq`, `\mathbb{R}` | `MSymbol`, `MStyle` | `alpha`, `<=`, `RR` (from one symbol table, not code) |
| Citation | `\cite{knuth84}` | `Cite(keys)` | `@knuth84` |
| Anything else | unknown command or environment | `Unsupported` | `/* unsupported: \foo */` + a warning |

Two rules come from Typst's semantics, not LaTeX's. Typst headings are unnumbered by default, so numbering is switched on once for the whole document. A Typst citation only compiles when the document has a bibliography, so a document that cites gets one warning telling the user to add `#bibliography("…")`.

## Diagnostics and unsupported input

The converter never drops input silently: anything it cannot convert stays visible in the output and is reported with its line in the `.tex` file.

- **Source positions everywhere.** Every node in all three trees carries a span (file, start, end), so a warning raised in any stage points at the original line: `report.tex:12:1: warning: command \foo is not supported yet`.
- **Unsupported constructs.** An unknown command or environment becomes an `Unsupported` node and is printed as a Typst comment, `/* unsupported: \foo */`, plus a warning. A planned `--strict` flag turns these warnings into errors.
- **Ignored on purpose.** Preamble commands and layout settings are skipped with a warning, following the logical-not-visual goal.
- **Syntax errors.** An unbalanced brace or a mismatched `\end` stops the conversion with an error. At the end of the file the error points at the construct left open, e.g. the `\section` whose `{` was never closed.

## Testing

Four test layers each catch a different kind of bug, and all four run today. CI runs `ruff` (format and lint) and `pytest` on every pull request to `main`.

| Layer | What it checks | Example |
| --- | --- | --- |
| Unit, per stage | one stage on a hand-built input tree | an IR `Heading(1, unnumbered)` becomes `#heading(numbering: none)[…]` |
| End to end | the whole pipeline on short LaTeX strings | `\section[Short]{Long title}` → `= Long title` |
| Golden (snapshot) | the whole pipeline on a corpus of `.tex` files against a reviewed expected `.typ` | one corpus file per feature, plus real papers |
| Compile | every golden output compiles in Typst (via `typst-py`) without errors | catches escaping bugs a text comparison misses |

The golden corpus is `tests/golden/`: each `.tex` file has a reviewed `.typ` next to it. To add a case, write the `.tex` and run `uv run python -m tests.update_golden <name>`. The same command, with no name for the whole corpus, rewrites the expected files after an intended change and prints the diff to review. The span test walks all three trees of every corpus file, so a new feature's golden file also checks its source positions.

Pandoc's own LaTeX → Typst conversion (`pandoc -f latex -t typst`) serves as a baseline to compare against in the final report.

## Current status

The full four-stage pipeline runs end to end for sections and plain paragraphs. Every other feature plugs into this skeleton without changing it.

| Area | State |
| --- | --- |
| Pipeline, CLI, diagnostics | working: `latex2typst in.tex -o out.typ`, warnings as `file:line:col` |
| Parsing (pylatexenc + adapter) | working, `&` is its own node (`AlignTab`); math parser not started |
| Sections | done: three levels, numbered and starred, mixed numbering |
| Paragraphs, escaping | done: Typst markup characters and line-start markers are escaped |
| Text styles, references, lists, tables, math, citations | not started |
| Tests | all four layers and the span test run; the golden corpus covers sections, paragraphs, escaping and unsupported input |

What the converter does today, on a sample report:

| LaTeX input | Typst output |
| --- | --- |
| any numbered heading in the file | `#set heading(numbering: "1.")` once, at the top |
| `\section{The Lighthouse Project}` | `= The Lighthouse Project` |
| `\subsubsection*{Unexpected Findings}` | `#heading(level: 3, numbering: none)[Unexpected Findings]` |
| `\foo{x}` (unknown) | `/* unsupported: \foo */x` + a warning with its line |
