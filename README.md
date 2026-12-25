# Clean Docs

Turn plain writing into a clean PDF and a document Google Docs can edit.

```bash
git clone https://github.com/nico-cardena18/clean-docs && cd clean-docs
python3 -m cleandocs examples/sample.md --force
```

That makes `sample.pdf` and `sample.docx`. You need Python 3.10 or newer. There is nothing to install: no Word, no browser, no LaTeX, no packages.

## Why

AI tools write in Markdown. People send PDFs and Google Docs. Pasting one into the other leaves stray `**` and `#` marks, broken tables and lists that aren't lists. Clean Docs makes the file properly, on your computer, and your writing never leaves it.

## Get it into Google Docs

1. Go to drive.google.com, choose **New**, then **File upload**, and pick the `.docx`.
2. Open it and choose **File**, then **Save as Google Docs**.

Headings, lists and tables come through as real ones, so the outline and the table tools work.

## Options

| Option | What it does |
|---|---|
| `-o report.pdf` | Make one file. The name ends in `.pdf` or `.docx` |
| `--footer "Acme, draft"` | Text at the bottom left of each page |
| `--page a4` | A4 instead of US Letter |
| `--force` | Replace a file that is already there |

## What it handles

Headings, bold, italic, code, links, nested lists, numbered lists, tables, quotes and code blocks. Table headers repeat on each new page.

## What it doesn't do yet

- Pictures. An image becomes its description and address.
- Fonts beyond Western European letters in the PDF. It tells you when a character couldn't be drawn. The `.docx` keeps every character.
- Footnotes, math and comments.

If you need those, [Pandoc](https://pandoc.org) is excellent and does far more.

## Use it with Claude

Copy `skills/clean-docs` into your skills folder, or in Claude Code:

```
/plugin marketplace add nico-cardena18/clean-docs
/plugin install clean-docs@clean-docs
```

Then say: "Make this a clean PDF and a Google Doc."

## Help wanted

Good first ones: pictures in the `.docx`, a check box list, a choice of font in the PDF. Run `python3 -m unittest` before you open a pull request. Use made-up text in tests and examples.

MIT license. Built by Nico Cardena.
