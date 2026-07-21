---
name: build-submission-docx
description: >
  This skill should be used when an agent needs to generate a polished
  Word submission document from Markdown via Pandoc, including a branded
  cover page, Chinese-friendly typography (justified body, 2-char indent,
  1.5 line spacing, 等线/黑体 fonts), and table/code/quote style
  refinement. Ideal for competition submissions, project reports, and
  technical documentation that must look professional in Word.
---

# Build Submission Docx

Produce a competition-grade Word document through a two-step pipeline:
generate a reference template with cover page and styles, then polish a
Pandoc-converted docx for Chinese-friendly typography.

## Start The Pipeline

1. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/docx-builder
   ```

2. Copy `config.example.yml` to `config.yml` and set the title, team
   name, cover image, and font preferences.

3. Ensure Pandoc is installed (`pandoc --version`).

## Generate The Reference Template

```bash
pip install -r requirements.txt
python scripts/build_reference_doc.py              # uses config.yml
python scripts/build_reference_doc.py --output my-ref.docx
```

This creates a `.docx` with:
- A cover page (hero image + title + team name + tagline)
- Normal style: 等线 11pt, 1.5 line spacing
- Heading styles: 黑体, sized H1/H2/H3
- Quote and Source Code styles tuned for CJK readability

## Convert And Polish

```bash
# Step 1: Pandoc converts Markdown to docx using the reference template
pandoc input.md -o draft.docx --reference-doc=reference.docx

# Step 2: Polish typography for Chinese submission
python scripts/polish_docx.py --input draft.docx --output final.docx
python scripts/polish_docx.py --input draft.docx    # overwrite in place
```

The polish step:
- Enforces A4 margins
- Applies justified alignment + 2-char first-line indent + 1.5 spacing to body
- Keeps code blocks, quotes, lists, and tables left-aligned and readable
- Unifies table style to Table Grid with consistent fonts

## Configure

Edit `config.yml` to customize:
- Cover content (title, subtitle, team name, tagline, image)
- Page margins and dimensions
- Body/heading fonts and sizes (swap 等线/黑体 for other CJK fonts)
- First-line indent depth

## Guardrails

- Pandoc must be installed separately (not a Python package).
- The reference template is regenerated from config; do not hand-edit it.
- The polish step modifies the docx in place by default — pass `--output`
  to write elsewhere.
- CJK font availability depends on the system; 等线 and 黑体 are standard
  on Windows. On macOS, substitute with PingFang SC / STHeiti.
