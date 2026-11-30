import argparse
import sys
from pathlib import Path

from latex2typst.diagnostics import Diagnostic, Severity, format_diagnostic
from latex2typst.latex import LatexSyntaxError
from latex2typst.pipeline import transpile


def main():
    p = argparse.ArgumentParser(description="Convert LaTeX to Typst")
    p.add_argument("input", help="input .tex file")
    p.add_argument("-o", "--output", help="output .typ file")
    args = p.parse_args()

    source = Path(args.input).read_text(encoding="utf-8")
    try:
        result = transpile(source, file=args.input)
    except LatexSyntaxError as e:
        diag = Diagnostic(Severity.ERROR, e.message, e.span)
        print(format_diagnostic(diag, source), file=sys.stderr)
        sys.exit(1)

    for diag in result.diagnostics.items:
        print(format_diagnostic(diag, source), file=sys.stderr)

    out = Path(args.output) if args.output else Path(args.input).with_suffix(".typ")
    out.write_text(result.output + "\n", encoding="utf-8")
    print(f"Written {out}")


if __name__ == "__main__":
    main()
