# MarkItDown internals: what it does to a PDF, and how it is packaged for Claude

Research date: 6 Dec 2026. Sources read: repo `main` branch source files, package READMEs, PyPI, GitHub issues, community SKILL.md files.

## 1. Core PDF converter: library, output, what it drops

### Takeaway
The built-in converter reads only the PDF's text layer. It uses pdfplumber word positions to find form-like tables, and pdfminer.six (default `LAParams()`) for everything else. It outputs plain Markdown text, with pipe tables only for pages it judges to be "forms". It inserts no page markers. It drops vector lines, geometry, images and positions, and it can lose rotated or vertical text. No OCR.

### Cited Findings
- File: `packages/markitdown/src/markitdown/converters/_pdf_converter.py`. Optional imports: `pdfminer`, `pdfminer.high_level`, `pdfplumber`, plus `open_pdf` / `extract_text` from `converter_utils._pdf`. A missing dependency raises `MissingDependencyException` (install with the `[pdf]` extra). — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- Per page, pdfplumber `page.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3)` is called. Words are grouped into rows by rounding each word's `top` to a 5-point bucket. Global column positions come from rows with 3+ columns. Column tolerance is adaptive, clamped to 25–50 pt. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- A page counts as a "form" only if at least 20% of rows are table rows. It is rejected as non-form if average column width is under 30 pt, density is over 10 columns per inch, or the column count is over a page-width-scaled maximum. Form regions become pipe-delimited Markdown tables with a header separator row. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- pdfplumber's `extract_tables()` (line-based table finding) is **not** used. Helpers `_extract_tables_from_words` and `_to_markdown_table` are defined but never called. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- Fallbacks: if no page is a form, the whole document goes through pdfminer text extraction "for prose spacing". Any exception (other than `ResourceLimitExceeded`) triggers a full pdfminer re-extraction. Empty output triggers pdfminer again. Afterwards `_merge_partial_numbering_lines` joins MasterFormat-style lines such as `.1` to the next line, and an output-size budget is checked. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- `accepts()`: `.pdf` extension or `application/pdf` MIME type; rejects files with a ZIP header. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- No page markers are inserted by the converter; page chunks are joined by a `PdfTextParts.join()` helper (separator not visible in the converter file). — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- `converter_utils/_pdf.py`: `extract_text` is a custom wrapper, **not** `pdfminer.high_level.extract_text`. It builds `PDFResourceManager` + a bounded `TextConverter` + `PDFPageInterpreter` over `PDFPage.get_pages`, with `LAParams()` (defaults; so `detect_vertical=False`). No form-feed or page separator is added in this file. A `_BoundedCharacters` mixin charges a per-character budget (resource limits against hostile PDFs). — [converter_utils/_pdf.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converter_utils/_pdf.py)
- No image extraction and no OCR in the core PDF converter. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- README: the LLM image-description option (`llm_client`, `llm_model`) is "currently only for pptx and image files", i.e. not PDFs in core. — [README](https://github.com/microsoft/markitdown)
- Rotated pages (issue #2918, 25 Nov 2026, Backlog, no maintainer reply): on 0.1.9 with defaults, PDFs with some pages rotated 90/180/270° lost words in 15 of 20 runs, pooled recall 0.61, no error raised. On one 90° page, plain pdfminer.six had recall 0.00 with default `LAParams` and 1.00 with `detect_vertical=True`; the reporter's rerun points to pdfminer skipping vertical text by default. — [Issue #2918](https://github.com/microsoft/markitdown/issues/2918)
- CAD-exported PDFs (issue #2667, 7 Oct 2026, open, no maintainer reply; PR #2668 open): output is "successful but incomplete". A synthetic floor plan returned only the room labels, no outlines or spatial relations; a geometry-only plan returned effectively empty output. The OCR plugin did not help, because a vector plan has no embedded raster images. SHX text may be exported as geometry, comments or hidden text, so it can vanish too. PR proposes opt-in `--reject-cad-pdfs` / `reject_cad_pdfs=True`, keyed on Creator/Producer metadata; in the author's test it rejected 5 of 7 public drawing PDFs (AutoCAD, Revit, SOLIDWORKS, MicroStation); 2 (PowerPoint, scanner producers) evaded it. — [Issue #2667](https://github.com/microsoft/markitdown/issues/2667)
- Other open PDF issues: #2927 table row split when words' tops differ slightly (27 Nov 2026); #2580 one form-like page makes the rest of the document interleave two-column text (2 Oct 2026); #2560 bottom-to-top table headers reversed (28 Sep 2026); #2370 paragraph breaks inside sentences (2 Sep 2026); #2336 RTL order and table columns lost (24 Aug 2026); #1419 "Table extraction from PDF is advertised but completely absent" (17 Sep 2025); #1404 cannot filter headers/footers/page numbers (26 Aug 2025). — [Issues search](https://github.com/microsoft/markitdown/issues?q=is%3Aissue+pdf+table)

### Inferences
- For an architect's drawing PDF (vector, CAD export) the core output is a loose bag of text strings: room names, title-block text, notes, maybe dimension strings if they are real text. Positions, scale, lines, hatching, and which label belongs to which room are lost. Nothing in it can be measured.
- Dimension text set vertically (common on plans and sections) is at risk of being dropped silently, because default `LAParams` has `detect_vertical=False`.
- Title-block and schedule grids may trigger the "form" heuristic, and issue #2580 shows a single form-like page can then corrupt the reading order of other pages.
- No page markers means the source page of a string cannot be recovered from the output (relevant to our "every quantity has a source" rule).

### Gaps
- Exact separator used by `PdfTextParts.join()` (the `_pdf_limits.py` raw URL returned 404; the file may sit at another path). Not confirmed whether pages are separated by blank lines, form feeds or nothing.
- Default numeric resource limits (max chars, pages) not read.
- No tested output on a real UK planning drawing; findings rely on the issue reporters' synthetic and public tests.

## 2. Azure Document Intelligence (and Content Understanding) option

### Takeaway
An optional cloud converter sends the file to Azure Document Intelligence, model `prebuilt-layout` by default, and gets Markdown back (tables, headings, OCR of scans). It adds tables, layout and OCR, but the document leaves the machine and is billed per page.

### Cited Findings
- Extra `[az-doc-intel]`; CLI `-d` with an endpoint, or Python `docintel_endpoint`. If `AZURE_API_KEY` is unset, it uses `DefaultAzureCredential`. — [README](https://github.com/microsoft/markitdown)
- Converter uses the `azure.ai.documentintelligence` SDK `DocumentIntelligenceClient`, default `model_id="prebuilt-layout"` (other prebuilt or custom models allowed). Requests `markdown` content format; strips HTML comments; prepends structured fields as YAML front matter. — [_doc_intel_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_doc_intel_converter.py)
- "No add-ons are enabled by default"; callers may pass a `features` list; `query_fields` adds `QUERY_FIELDS`. The code does not reference `ocrHighResolution`, `formulas` or `styleFont`. OCR file types: PDF, JPEG, PNG, BMP, TIFF; Office types (DOCX, PPTX, XLSX, HTML) without OCR features. User agent `markitdown-docintel/<version>`. — [_doc_intel_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_doc_intel_converter.py)
- README notes some add-ons (e.g. formulas) cost extra. A second cloud option, `[az-content-understanding]` (Azure Content Understanding), also handles PDFs with cloud layout analysis and OCR for scans. — [README](https://github.com/microsoft/markitdown)
- Pricing: official Azure page bills per 1,000 pages, with a free tier of 0–500 pages/month; dollar rates did not render in fetches. A non-official Microsoft Q&A answer says ~$1.50/1,000 pages for Read and ~$10/1,000 pages for prebuilt-layout — unverified. — [Azure pricing](https://azure.microsoft.com/pricing/details/ai-document-intelligence/); [Microsoft Q&A](https://learn.microsoft.com/en-us/answers/a/12439288)
- The K-Dense skill warns the Azure route sends content outside the local process and says to confirm the task authorises that provider for private material. — [K-Dense SKILL.md](https://raw.githubusercontent.com/K-Dense-AI/scientific-agent-skills/main/skills/markitdown/SKILL.md)

### Inferences
- Layout output is still text and tables, not geometry: it will not give line lengths or areas from a vector drawing.
- Sending a firm's drawings to Azure is a third-party data transfer; under our two-environments rule (ADR 0001) it would need the firm's consent and a decision record.

### Gaps
- Confirmed current dollar rate for prebuilt-layout (page did not render prices).
- Whether `ocrHighResolution` (useful for small drawing text) can be passed via `features` in practice; not tested.

## 3. OCR and LLM image-description options

### Takeaway
There is now an official OCR plugin in the Microsoft repo, `markitdown-ocr`, which uses any OpenAI-compatible vision LLM. It OCRs embedded raster images in PDF/DOCX/PPTX/XLSX and renders text-less (scanned) PDF pages at 300 DPI for the LLM. It does nothing for vector-only drawings.

### Cited Findings
- Repo `packages/` holds four packages: `markitdown`, `markitdown-mcp`, `markitdown-ocr`, `markitdown-sample-plugin`. — [packages/](https://github.com/microsoft/markitdown/tree/main/packages)
- Plugins are off by default; enable with `--use-plugins` or `enable_plugins=True`. README: `markitdown-ocr` "adds OCR support to PDF, DOCX, PPTX, and XLSX converters"; without an `llm_client`, OCR is skipped silently. — [README](https://github.com/microsoft/markitdown)
- markitdown-ocr: no new ML or binary dependencies; reuses `llm_client`/`llm_model`; works with any OpenAI-API client (`OpenAI()`, `AzureOpenAI(...)` shown); optional `llm_prompt`. PDF: embedded images extracted by position and OCR'd inline in reading order; pages with no extractable text are rendered at 300 DPI and sent whole; PyMuPDF used as a fallback renderer for malformed PDFs. LLM failures emit a warning and conversion continues. Requires `markitdown>=0.1.10,<0.2.0`. README calls itself the initial 0.1.0 release. — [markitdown-ocr README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-ocr/README.md)
- Conflict: K-Dense skill (reviewed 1 Oct 2026) cites `markitdown-ocr==0.1.1`, says `[all]` does not install it, and the 0.1.8 CLI has no flags for the plugin's LLM client, so it must be set up in Python. — [K-Dense SKILL.md](https://raw.githubusercontent.com/K-Dense-AI/scientific-agent-skills/main/skills/markitdown/SKILL.md); vs [markitdown-ocr README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-ocr/README.md)
- Issue #2667 reports the OCR plugin did not recover a labelled vector plan, because it takes the text path when text exists and there are no raster images. — [Issue #2667](https://github.com/microsoft/markitdown/issues/2667)

### Inferences
- The "OCR" is really a vision LLM call. With Claude this would mean an OpenAI-compatible endpoint for Claude, plus an API key on the machine running it, which differs from Claude reading the page directly in the firm's app.
- A drawing PDF with any text layer is not treated as scanned, so its geometry is never rendered for the LLM.

### Gaps
- Published version of markitdown-ocr on PyPI and its date (not fetched).
- No third-party OCR plugin (e.g. Tesseract-based) was confirmed in this pass.

## 4. Scanned PDFs without the Azure option

### Takeaway
Core MarkItDown alone returns little or nothing for a scanned PDF (no OCR). Scans need either `markitdown-ocr` plus a vision LLM, or the Azure Document Intelligence / Content Understanding converters.

### Cited Findings
- Core PDF converter reads only the text layer; no OCR step. — [_pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- K-Dense skill: the built-in converter "does not perform local OCR on scanned pages". — [K-Dense SKILL.md](https://raw.githubusercontent.com/K-Dense-AI/scientific-agent-skills/main/skills/markitdown/SKILL.md)
- markitdown-ocr detects pages with no extractable text and renders them at 300 DPI for the LLM. — [markitdown-ocr README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-ocr/README.md)

### Inferences
- There is no offline, model-free OCR path in the official packages.

### Gaps
- None material.

## 5. markitdown-mcp

### Takeaway
Official MCP server in the same repo. One tool, `convert_to_markdown(uri)`. STDIO by default, HTTP/SSE optional. No auth; reads any file the user can read.

### Cited Findings
- Tool: `convert_to_markdown(uri)`; URI schemes `http:`, `https:`, `file:`, `data:`. — [markitdown-mcp README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-mcp/README.md)
- Run: `pip install markitdown-mcp`; `markitdown-mcp` (STDIO) or `markitdown-mcp --http --host 127.0.0.1 --port 3001` (Streamable HTTP + SSE). Docker image from provided Dockerfile; mount a host folder at `/workdir` for local files. — [markitdown-mcp README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-mcp/README.md)
- Claude Desktop: README recommends Docker; `claude_desktop_config.json` `mcpServers` entry running `docker run --rm -i markitdown-mcp:latest`, plus `-v` mapping for local files. — [markitdown-mcp README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-mcp/README.md)
- Security: no authentication; runs with the starting user's privileges; HTTP binds to localhost by default but any local process can reach it; can read any accessible file and fetch network data; advise VM/container isolation. — [markitdown-mcp README](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown-mcp/README.md)

### Inferences
- The MCP tool exposes only the converter's default path; there is no argument to enable plugins, Azure, or a page range, so a drawing PDF returns the same lossy text as the core converter.
- It returns one Markdown string with no page markers, so Claude loses page provenance.

### Gaps
- Whether the MCP server passes `enable_plugins` or Azure settings via environment variables (README did not say).
- markitdown-mcp version number.

## 6. MarkItDown as a Claude Agent Skill

### Takeaway
No official Anthropic or Microsoft "markitdown" skill was found. Many community SKILL.md files exist, mostly copies of one K-Dense-AI original, describing install, CLI and Python usage.

### Cited Findings
- Search of the anthropics/skills repo context found no markitdown skill; all hits were third-party. — [search results incl. claudemarketplaces](https://claudemarketplaces.com/skills/davila7/claude-code-templates/markitdown)
- K-Dense-AI `scientific-agent-skills/skills/markitdown/SKILL.md`: name `markitdown`; description: convert documents to Markdown for "text analysis, search, and LLM/RAG ingestion"; MIT; requires Python 3.10–<3.15 and uv; examples target MarkItDown 0.1.8; metadata version 2.5, last reviewed 2026-10-01, author K-Dense Inc. Body: PDF converter extracts existing text only; suggests a layout-aware parser for bounding boxes; covers markitdown-ocr, Azure DI / Content Understanding, and markitdown-mcp (prefer STDIO; HTTP/SSE "has no authentication; keep it bound to `127.0.0.1`"). — [K-Dense SKILL.md](https://raw.githubusercontent.com/K-Dense-AI/scientific-agent-skills/main/skills/markitdown/SKILL.md)
- davila7/claude-code-templates copy (also on Smithery) notes it originated from k-dense-ai/claude-scientific-skills; lists PDF, DOCX, PPTX, XLSX, images (with OCR), audio, HTML, YouTube, EPUB; shows LLM image descriptions via OpenRouter. — [davila7 SKILL.md](https://raw.githubusercontent.com/davila7/claude-code-templates/HEAD/cli-tool/components/skills/scientific/markitdown/SKILL.md); [Smithery](https://smithery.ai/skills/davila7/markitdown)
- Other listings: coroboros (bash wrapper with Azure DI flag), julianobarbosa, raychang (via `uvx`), openclaw, intellectronica ("markdown-converter"). Some listings note they are not security-audited. — [skills.sh coroboros](https://skills.sh/coroboros/agent-skills/markitdown); [skills.sh julianobarbosa](https://skills.sh/julianobarbosa/claude-code-skills/markitdown-skill); [tessl K-Dense review](https://tessl.io/registry/skills/github/K-Dense-AI/scientific-agent-skills/markitdown/review)
- One Tessl listing says a K-Dense version targets MarkItDown 0.1.6 (26 May 2026), which conflicts with the 0.1.8 in the current SKILL.md; likely an older snapshot. — [tessl K-Dense review](https://tessl.io/registry/skills/github/K-Dense-AI/scientific-agent-skills/markitdown/review)

### Inferences
- These skills are thin wrappers: they shell out to the same converter, so they add no drawing capability.
- A skill needs Python and `pip`/`uv` in the execution sandbox; it fits Claude Code or the Claude app's code execution, not a bare chat.

### Gaps
- Direct listing of anthropics/skills not fetched; "no official skill" rests on search results.
- No MarkItDown entry confirmed in the official Claude plugin catalog.

## 7. Version, licence, maintenance

### Takeaway
MIT, very active, latest 0.1.10 on 3 Dec 2026 (still 0.1.x, pre-1.0). PDF fidelity issues (tables, layout, rotation, CAD) are open with little maintainer response.

### Cited Findings
- PyPI: latest 0.1.10 (3 Dec 2026); 0.1.9 (21 Oct 2026); 0.1.8 (21 Sep 2026); 0.1.7 (29 Jul 2026); 0.1.6 (26 May 2026); 0.1.5 (20 Feb 2026); 0.1.4 (1 Dec 2025). MIT. Python >=3.10,<3.15. — [PyPI](https://pypi.org/project/markitdown/)
- GitHub: MIT; ~200k stars, ~15.3k forks, 435 commits (as fetched Dec 2026). Extras: `[all]`, `[pdf]`, `[docx]`, `[pptx]`, `[xlsx]`, `[xls]`, `[outlook]`, `[az-doc-intel]`, `[az-content-understanding]`, `[audio-transcription]`, `[youtube-transcription]`. — [GitHub repo](https://github.com/microsoft/markitdown)
- Open PDF issues listed in section 1; #2667 (CAD) and #2918 (rotation) have no maintainer reply; #1419 (tables "advertised but completely absent") open since Sep 2025. — [Issues](https://github.com/microsoft/markitdown/issues?q=is%3Aissue+pdf+table)

### Inferences
- Pre-1.0 and fast-moving: the PDF converter internals (form heuristic, bounded pdfminer wrapper) changed within 2026, so behaviour should be pinned to a version if used.

### Gaps
- Release notes for 0.1.10 (what changed in PDF handling) not read.
