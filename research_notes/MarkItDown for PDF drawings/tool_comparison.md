# MarkItDown vs other Python PDF extraction tools (for PDF drawings)

Scope: MarkItDown, PyMuPDF (fitz: get_text "dict"/"words", get_drawings, pymupdf4llm), pdfplumber, pdfminer.six,
Docling, Marker, Unstructured, Claude native PDF reading. Checked December 2026. Fetched pages are cited inline;
anything from memory and not re-checked is put under Gaps or marked "unverified".

## Comparison table

Legend: Y = yes, built in. P = partial / indirect. N = no. ? = not confirmed from a source.

| Tool | Word coords | Rotation | Font size | Tables | Vector paths (lines/polylines/curves) | Images | OCR for scans | Speed | Licence | Fully local |
|---|---|---|---|---|---|---|---|---|---|---|
| MarkItDown (MS) | N in output (used internally, dropped) | N | N | P (heuristic borderless tables from word x-positions) | N | N | P (plugin `markitdown-ocr` needs an LLM client; Azure Doc Intelligence option is cloud) | fast-ish (pdfplumber + pdfminer, no ML) | MIT | Y for core; N for OCR/Azure paths |
| PyMuPDF `get_text("dict"/"rawdict")` | Y (bbox per block/line/span/char; origin) | Y (`dir` unit vector per line, `wmode`) | Y (`size`, `font`, `flags`) | Y (`find_tables`) | Y (`get_drawings`: l, re, qu, c items, width, colour, dashes, closePath) | Y (image blocks, transform) | Y (Tesseract integration) | fastest of the classic libs | AGPL-3.0 or Artifex commercial | Y |
| PyMuPDF `get_text("words")` | Y `(x0,y0,x1,y1,word,block,line,word_no)` | N (axis-aligned bbox only; use dict `dir`) | N | - | - | - | - | very fast | AGPL / commercial | Y |
| pymupdf4llm (now inside pymupdf 2.x) | P (`extract_words=True` adds get_text("words") per page) | N in Markdown | used for header detection | Y (Markdown tables; `table_strategy`) | P (only clustered graphics bboxes in `page_chunks`; vectors used for table detection) | Y (write/embed images) | ? (OCR options not confirmed) | fast, no GPU; slow on pages with very many vector objects | AGPL-3.0 | Y |
| pdfplumber | Y (chars: x0, top, fontname, size; words) | Y (`upright`, `matrix`; CTM helper gives angle) | Y | Y (find/extract_tables, tunable) | Y (`.lines`, `.rects`, `.curves` with points) | Y (`.images` positions) | N | slow (pdfminer-based) | MIT | Y |
| pdfminer.six | Y (LTChar etc., layout hierarchy) | P (char matrix) | Y | N | P (LTLine/LTRect/LTCurve, unverified this session) | P | N | slowest (227 s vs 8 s PyMuPDF on 7,031 pages) | MIT (unverified this session) | Y |
| Docling (IBM) | P (DoclingDocument JSON has provenance bboxes per element, unverified this session) | ? | N in Markdown | Y (TableFormer, ML) | N (not mentioned) | Y (picture classification) | Y | ~3.1 s/page x86 CPU, 0.49 s/page L4 GPU (v2.5.2) | MIT code; models separate | Y |
| Marker (Datalab) | P (JSON block polygons, not per word) | ? | N | Y (ML; `--use_llm` improves) | N | Y (base64 in JSON) | Y (Surya; fast mode ONNX) | 16.9-23.6 pg/s own bench; >16 s/page CPU in Docling's 2024 test | Code Apache-2.0 now; weights modified OpenRAIL-M, free under $5M revenue/funding, else paid | Y (needs PyTorch; GPU/Docker for VLM modes); `--use_llm` calls cloud LLMs |
| Unstructured (OSS) | P (element coordinates in metadata, unverified this session) | ? | N | P (hi_res table inference) | N | P | Y (hi_res / ocr_only) | fast strategy quick; hi_res 4.2 s/page CPU (Docling test) | Apache-2.0 (unverified this session) | Y (OSS lib); hosted API is cloud |
| Claude native PDF | N (no coordinates returned) | seen visually | seen visually | Y (reads visually) | seen visually only, not as numbers | Y (each page as image) | Y (vision) | API call; 1,500-3,000 text tokens + up to 1,568 image tokens per page | Commercial API terms | N (cloud model) |

## Which tools give text WITH coordinates and vector geometry (to tie dimension text to drawn lines)?

### Takeaway
Only PyMuPDF (text dict + `get_drawings`) and pdfplumber (chars/words + lines/rects/curves), and below them pdfminer.six,
give both word positions and drawn vector paths in one coordinate system. MarkItDown, Docling, Marker, Unstructured
and Claude's own PDF reading output Markdown/elements and drop the line geometry. For dimension-to-line work,
PyMuPDF is the richest and fastest; pdfplumber is the MIT-licensed fallback.

### Cited Findings
- MarkItDown's PDF converter uses pdfplumber (`page.extract_words`, `page.extract_text`) and pdfminer `extract_text` as fallback; it uses word `top`, `x0`, `x1` internally to group rows/columns into pipe tables, but output is Markdown text only and it extracts no images — [MarkItDown _pdf_converter.py](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- MarkItDown also merges MasterFormat-style numbering lines (`_merge_partial_numbering_lines`) and enforces a resource budget (`ResourceLimitExceeded`) — [same file](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- PyMuPDF `get_text("dict")`: spans carry `bbox`, `origin` (baseline point), `font`, `size`, `flags`, `color`; lines carry `dir` = (cos, -sin) and `wmode`; `rawdict` gives per-char; vector blocks (type 3) also exist; words tuple is `(x0, y0, x1, y1, word, block_no, line_no, word_no)` — [PyMuPDF TextPage docs](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- For non-horizontal text use `recover_*_quad` functions to get exact quads (word bbox is axis-aligned) — [PyMuPDF TextPage docs](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- PyMuPDF `get_drawings()` returns one dict per path with `items` (`l` line, `re` rect, `qu` quad, `c` cubic Bezier with points), `rect`, `color`, `fill`, `width`, `closePath`, `dashes`, `lineCap`, `lineJoin`, `opacity`; it ignores clipping and returns all paths — [PyMuPDF drawing recipes](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- PyMuPDF's own feature matrix marks vector graphics extraction as "Limited" for pdfplumber/pdfminer and full for PyMuPDF — [PyMuPDF About](https://pymupdf.readthedocs.io/en/latest/about.html)
- pdfplumber exposes chars with `x0`, `top`, `fontname`, `size`, `upright`, `matrix`; `extract_words`; `.lines`, `.rects`, `.curves`, `.images`, `.annots`; tables via `find_tables`/`extract_tables`; visual debugging `to_image()`; no OCR; built on pdfminer.six; MIT — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfminer.six produces an ordered hierarchy of layout objects (LTChar, LTAnno, lines, boxes) — [pdfminer.six docs](https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html)
- pymupdf4llm `extract_words=True` adds a "words" key from get_text("words") per page chunk; `page_chunks` can hold a "graphics" key with bboxes of clustered vector graphics (not the paths themselves); vectors are mainly used for table detection — [pymupdf4llm API source](https://pymupdf.readthedocs.io/en/latest/_sources/pymupdf4llm/api.rst)
- Marker JSON has a block tree with `polygon` bounding boxes in page points, plus images in base64 — block level, not words or paths — [Marker README](https://github.com/datalab-to/marker)
- Claude PDF support converts each page to an image and supplies the page's extracted text alongside it; no coordinates are described as returned — [Claude PDF support docs](https://platform.claude.com/docs/en/build-with-claude/pdf-support)

### Inferences
- MarkItDown is the wrong base for drawings: it sees word positions but throws them away, and never sees lines. Any
  "tie this 3600 to that wall line" step needs PyMuPDF or pdfplumber underneath.
- Best combo for geometry: PyMuPDF `get_text("rawdict")` (text, size, angle) + `get_drawings()` (lines/polylines as `l`
  item chains), both in the same unrotated page space. Watch page `/Rotate`: PyMuPDF coordinates are in the unrotated
  page; use `page.rotation_matrix` when matching to rendered images (from PyMuPDF general knowledge, not checked this session).
- pdfplumber gives the same kinds of data under MIT, but slower; fine for small drawing sets (few pages, though CAD
  exports can have tens of thousands of path objects per page).
- Claude native reading is good for meaning (what a dimension refers to) but cannot give measured numbers back as
  geometry; pair it with a coordinate tool.

### Gaps
- Docling's DoclingDocument provenance (bbox per text item) and Unstructured's `coordinates` metadata were not confirmed
  from a fetched page this session.
- No source tested any of these tools on architectural/CAD-exported PDF drawings specifically.
- `get_cdrawings()` (faster raw variant) performance numbers not found.

## Published benchmarks (table accuracy, layout fidelity, speed)

### Takeaway
Benchmarks target documents (papers, reports), not drawings, and disagree with each other. ML pipelines (MinerU,
Docling, Marker) lead on layout and tables; PyMuPDF leads on raw speed and plain text; MarkItDown ranks low on tables
and images. Vendor benchmarks (Datalab for Marker, IBM for Docling) favour their own tool.

### Cited Findings
- Speed, classic libraries (8 PDFs, 7,031 pages, text extraction): PyMuPDF 8.01 s, XPDF 27.42 s, PyPDF2 101.64 s, PDFMiner 227.27 s (Artifex's own numbers) — [PyMuPDF About](https://pymupdf.readthedocs.io/en/latest/about.html)
- pdfplumber README itself says PyMuPDF is substantially faster than pdfminer.six "(and thus also pdfplumber)" — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- Docling technical report (Docling 2.5.2, Marker 0.3.10, MinerU 0.9.3, Unstructured 0.16.5), seconds per page: x86 CPU Docling 3.1, Marker >16, MinerU 3.3, Unstructured 4.2; M3 Max Docling 1.27, Marker 4.2, Unstructured 2.7; L4 GPU Docling 0.49, Marker 0.86, MinerU 0.21; Unstructured gains nothing from GPU — [Docling report (arXiv 2501.17887)](https://arxiv.org/html/2501.17887v1)
- Marker's own OmniParseBench: Marker balanced 80.5 at 16.9 pg/s, Marker fast (CPU) 78.6 at 23.6 pg/s, Docling 67.5 at 2.1 pg/s, LlamaParse (hosted) 90.4 — vendor benchmark — [Marker README](https://github.com/datalab-to/marker)
- OmniDocBench v1.6 end-to-end leaderboard: MinerU-Pipeline overall 86.47 (text edit 0.055, table TEDS 81.88, read order 0.153); Marker 78.44 (0.157, 65.77, 0.243); Docling and Unstructured evaluated but without leaderboard rows; PyMuPDF4LLM and MarkItDown absent — [OmniDocBench](https://github.com/opendatalab/OmniDocBench)
- harningle (June 2025, qualitative, default settings): Docling and MinerU best "though still many problems"; MarkItDown (then pdfminer only) failed the simplest table and extracted no images; PyMuPDF4LLM missed section titles and "can't handle vector images at all" — [harningle blog](https://harningle.github.io/2025/06/11/pdf-parsers-a-benchmark.html)
- Search summaries of other benchmarks: pdf-bench reports pdfplumber best on tables (TEDS 93.4%) vs pymupdf4llm 84.8% and docling 84.5%, pymupdf4llm first overall; justin-aj finds PyMuPDF highest text accuracy, pdfplumber failing reading order on multi-column text; Adhikari et al. (DocLayNet) find PyMuPDF and pypdfium best for text; OpenDataLoader bench ranks MinerU > PyMuPDF4LLM > MarkItDown but did not re-run AGPL/GPL engines — [pdf-parser-benchmark](https://github.com/applied-artificial-intelligence/pdf-parser-benchmark), [justin-aj benchmark](https://github.com/justin-aj/pdf-extraction-benchmark), [Adhikari et al. arXiv 2410.09871](https://arxiv.org/html/2410.09871v2), [opendataloader-bench](https://github.com/opendataloader-project/opendataloader-bench) (seen via search snippets only, not fetched)

### Inferences
- MarkItDown has changed since the 2025 benchmarks: it now uses pdfplumber and builds borderless tables from word
  positions, so the "fails every table" result may be outdated. No 2026 benchmark re-tested it.
- No benchmark measures what matters for take-offs: tying dimension strings to vector lines on drawings. We must test
  on our own council drawings.

### Gaps
- No independent 2026 benchmark covering all eight tools on one corpus found.
- Claude native PDF reading has no published table/layout score against these tools that I found.

## Which suit LLM pipelines (Markdown) vs geometry pipelines?

### Takeaway
LLM/Markdown: MarkItDown, pymupdf4llm, Docling, Marker, Unstructured, Claude native. Geometry: PyMuPDF core, pdfplumber,
pdfminer.six. pymupdf4llm straddles both (Markdown plus optional word boxes), but still no vector paths.

### Cited Findings
- MarkItDown emits Markdown; OCR only via `markitdown-ocr` plugin (LLM vision on embedded images, needs `llm_client`, silently skipped without one; plugins off by default) or Azure Document Intelligence / Content Understanding (cloud, billable) — [MarkItDown README](https://github.com/microsoft/markitdown)
- pymupdf4llm outputs Markdown, JSON and TXT, layout analysis without GPU, LlamaIndex/LangChain integration — [pymupdf4llm docs](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/index.html); the code now ships inside pymupdf 2.x, the `pymupdf4llm` package is an empty placeholder — [pymupdf4llm repo](https://github.com/pymupdf/pymupdf4llm)
- Docling exports Markdown, HTML, DocTags and "lossless JSON" (DoclingDocument); layout, reading order, tables, formulas, OCR, VLMs (GraniteDocling); runs locally/air-gapped — [Docling README](https://github.com/docling-project/docling); uses DocLayNet layout model and TableFormer — [Docling report](https://arxiv.org/abs/2501.17887)
- Marker outputs Markdown, JSON, HTML, chunks; `--use_llm` with Gemini/Claude/OpenAI/Ollama etc. (default gemini-3.5-flash) — [Marker README](https://github.com/datalab-to/marker)
- Unstructured `partition_pdf` strategies: `fast` (rule-based, not for image files), `hi_res` (layout model), `ocr_only`; table inference option — [Unstructured docs](https://docs.unstructured.io/open-source/concepts/partitioning-strategies)
- Claude PDF: up to 600 pages per request (100 if context window under 1M), 128 MB request; each page ~1,500-3,000 text tokens plus at most 1,568 image tokens; subject to vision limits — [Claude PDF support docs](https://platform.claude.com/docs/en/build-with-claude/pdf-support)

### Inferences
- The 1,568-token page image cap means a large A1 drawing is seen at low resolution by native Claude PDF reading; small
  dimension text may be unreadable without cropping/tiling pages to images ourselves.
- A hybrid fits drawings: geometry tool (PyMuPDF/pdfplumber) for numbers and positions, Claude for meaning on cropped
  page images.

### Gaps
- Unstructured `vlm` strategy and element coordinate metadata not confirmed from fetched docs.

## Licences and commercial-use constraints

### Takeaway
PyMuPDF and pymupdf4llm are AGPL-3.0 (or paid Artifex licence). Marker is NOT AGPL: code is now Apache-2.0, but model
weights carry a modified OpenRAIL-M licence free only under $5M revenue/funding. MarkItDown, pdfplumber, Docling code
are MIT. MinerU is AGPL (unverified this session).

### Cited Findings
- PyMuPDF/MuPDF: dual licence, open-source AGPL or commercial from Artifex (exclusive agent) — [PyMuPDF About](https://pymupdf.readthedocs.io/en/latest/about.html)
- pymupdf4llm: AGPL-3.0 — [pymupdf4llm repo](https://github.com/pymupdf/pymupdf4llm)
- Marker LICENSE file: Apache License 2.0 — [Marker LICENSE](https://github.com/datalab-to/marker/blob/master/LICENSE); weights: modified AI Pubs Open Rail-M, "free for research, personal use, and startups under $5M funding/revenue", paid plan beyond — [Marker README](https://github.com/datalab-to/marker)
- MarkItDown: MIT — [MarkItDown README](https://github.com/microsoft/markitdown)
- pdfplumber: MIT — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- Docling: code MIT, model licences separate per model — [Docling README](https://github.com/docling-project/docling)
- OpenDataLoader bench notes AGPL/GPL engines (marker, MinerU, PyMuPDF) are not runnable from its repo — [opendataloader-bench](https://github.com/opendataloader-project/opendataloader-bench) (search snippet)

### Inferences
- The brief's "AGPL for Marker" is out of date: Marker code was GPL-3.0 in earlier releases (from memory, unverified)
  and is Apache-2.0 now; the real limit is the weights' revenue cap.
- AGPL matters for us mainly if PyMuPDF runs inside a network service we offer to others. Under AGENTS.md rule 5 the
  firm's reading runs on their side via the plugin; a PyMuPDF script shipped to a firm still triggers AGPL source
  obligations on distribution. Get a legal view or buy the Artifex licence before shipping; pdfplumber (MIT) avoids it.

### Gaps
- pdfminer.six and Unstructured licences (believed MIT and Apache-2.0) not confirmed from fetched pages.
- Marker's earlier GPL history not re-checked; date of switch to Apache-2.0 not found.
- MinerU licence not fetched.
