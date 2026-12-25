---
name: clean-docs
description: Turn Markdown, notes or an AI reply into a clean PDF or a .docx that Google Docs can edit. Use when someone wants writing as a file, or their pasted text shows stray ** and # marks.
---
1. Save the text as a `.md` file. Keep the person's words. Use one `#` title, `##` sections, real lists and tables.
2. Run `python3 -m cleandocs <file.md>` from the Clean Docs folder. As a plugin, use `PYTHONPATH="${CLAUDE_PLUGIN_ROOT}" python3 -m cleandocs <file.md>`. Add `-o name.pdf` or `-o name.docx` if they want only one.
3. If it says some characters couldn't be drawn, tell them and give them the `.docx`.
4. Don't use `--force` on a file you didn't make unless they say so.
5. For Google Docs: upload the `.docx` to Drive, open it, then File, Save as Google Docs.
