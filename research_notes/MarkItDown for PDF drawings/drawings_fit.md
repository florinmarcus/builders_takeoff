# MarkItDown and text-to-Markdown converters on architectural PDF drawings: what they lose and what works instead

Scope note: about 14 searches and fetches, December 2026. No source tests MarkItDown on a real floor plan directly. Findings on drawings come from the MarkItDown source code, PDF library docs and bug trackers, CAD export docs, take-off vendor docs and arXiv papers. Vendor accuracy claims are marked as such.

## Does any source test MarkItDown (or pdfminer text dumps) on drawings? What do outputs look like?

### Takeaway
I found no published test of MarkItDown on architectural drawings. Its PDF path is plain text extraction. It uses pdfplumber word positions plus a pdfminer `extract_text` fallback, with no OCR, no rotation handling and no geometry. So on a drawing it can return only loose label and dimension strings, cut off from the lines they measure. On a scan or a sheet with outlined text, it returns empty or near-empty output with no error.

### Cited Findings
- MarkItDown's PDF converter opens each page with pdfplumber and tries a heuristic "form/table" pass, `page.extract_words(x_tolerance=3, y_tolerance=3)`. It groups rows by rounded `top` (y tolerance 5) and finds columns by x-position clustering. If no page reads as form-like, the whole file is re-extracted with pdfminer: `markdown = extract_text(pdf_bytes)`. — [MarkItDown `_pdf_converter.py` (main)](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- The same converter has no rotation detection and no OCR. Table detection uses word alignment only, not ruling lines or cell borders. A page is rejected as a table if its columns are too dense (`columns_per_inch > 10`, `avg_col_width < 30`), and a table region needs at least 20% aligned rows. It has a special case for MasterFormat-style ".1" partial numbering in specs. — [MarkItDown `_pdf_converter.py`](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- A third-party review says MarkItDown has no OCR in the core install or in any pip extra. An image-only PDF returns an empty string, with no error. An optional `markitdown-ocr` plugin, or an LLM client via `enable_plugins`, can describe embedded images. — [search summary of MarkItDown reviews (Thunderbit, Real Python)](https://thunderbit.com/blog/markitdown-review); [Real Python: avoiding MarkItDown's limitations](https://realpython.com/lessons/avoiding-markitdowns-limitations/)
- MarkItDown does not infer headings from font size, so all PDF lines come out at body level. — [Thunderbit MarkItDown review](https://thunderbit.com/blog/markitdown-review) (third-party)
- pdfminer.six's layout analysis assumes one text direction. The `detect_vertical` flag groups text as if the whole page were rotated 90 degrees. — [pdfminer.six docs: converting PDF to text](https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html)
- With mixed text directions (normal for drawings, where vertical dimension strings sit beside horizontal labels), users report broken output: 180-degree text in the wrong order, and sideways text split into single characters. Other extractors have the same problem: Poppler pdftotext splits rotated text into fragments, Okular splits vertical axis labels into letters, and PDFBox proposes extracting each rotation separately. — [Poppler issue 587](https://gitlab.freedesktop.org/poppler/poppler/issues/587); [KDE bug 407133](https://bugs.kde.org/show_bug.cgi?id=407133); [PDFBOX-4371](https://issues.apache.org/jira/browse/PDFBOX-4371)
- A LlamaIndex overview (vendor) says general document parsers handle tables and key-value fields well. It says they do not reason well over the non-linear layouts and multimodal elements of engineering drawings. — [LlamaIndex: best AI for engineering drawings](https://www.llamaindex.ai/insights/best-ai-for-engineering-drawings)
- An engineering-drawing study (WWT) found that OCR struggles with dense drawings: overlapping text, leaders, dimensions and clutter. It also found that recovered text does not link symbols, geometry and dimensions. Its BOM extraction on water/sewer drawings scored 75.4% precision, 79.6% recall and F1 77.5%. — [WWT: intelligent extraction from technical drawings](https://www.wwt.com/wwt-research/intelligent-extraction-from-technical-drawings)

### Inferences
- Likely MarkItDown output on a vector floor plan: one stream of tokens in roughly top-to-bottom, left-to-right reading order. Room names, dimension numbers ("3450", "2700"), grid letters, door tags ("D01") and title-block fields come out interleaved. Nothing says which wall or line a number belongs to. Vertical dimensions may come out letter by letter, reversed, or dropped. The table heuristic may falsely turn aligned dimension chains into pipe tables, or may reject them as too dense. This follows from the code, not from a published test.
- Plain text carries no line geometry. So areas, wall lengths and perimeters cannot be measured from MarkItDown output at all. Only stated figures can be read, and only without their context.
- A scale note ("1:100 @ A1") may come through as text. A graphic scale bar will not, because it is geometry.

### Gaps
- No public example of MarkItDown or pdfminer output on a real Revit, ArchiCAD or Vectorworks sheet was found. A local test on public council planning drawings would settle this cheaply.
- The MarkItDown helper module (`converter_utils/_pdf`) and its character budget were not inspected.

## What fraction of architect PDFs have a real text layer vs outlined text?

### Takeaway
No source gives a figure. The docs do show that outlined text is common and depends on the export path. AutoCAD SHX fonts always export as geometry; by default AutoCAD also adds hidden comments rather than real text. Some printer drivers turn all text into vectors. Revit falls back to raster for shaded or filled views. Expect a mix, and test each file.

### Cited Findings
- Autodesk: SHX fonts are geometric shapes and export to PDF as geometry that cannot be selected. AutoCAD's PDFSHX variable controls a workaround: 0 ignores SHX text, 1 (the default) stores it as hidden PDF comments, and 2 (newer releases, about 2024+) creates hidden real text. — [Autodesk PDFSHX system variable](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-MAC/files/GUID-C718E62B-317D-4BE3-9B33-36E046D9C316.htm); [Autodesk forum: searchable PDFs from SHX fonts](https://forums.autodesk.com/t5/autocad-forum/searchable-pdfs-from-shx-fonts/td-p/6621435)
- SHX comments are not searched by many PDF tools. Acrobat needs "search comments" turned on, and Bluebeam needs a markups search. Text extractors that read only the content stream (like pdfminer) will miss them. — [Autodesk forum thread](https://forums.autodesk.com/t5/autocad-forum/searchable-pdfs-from-shx-fonts/m-p/9474232)
- Autodesk's PDF export help says text in SHX fonts is always converted to geometry. — [Autodesk Export to PDF Options (DWG TrueView 2027)](https://help.autodesk.com/cloudhelp/2027/ENU/DWGTrueView/files/GUID-6037A6D2-CEF3-40C6-A7BD-E692B6B01D1D.htm)
- Bluebeam: AutoCAD text often exports as vector line segments. TrueType text stays searchable only with width factor 1.0 and no oblique. SHX is vectorised by default. Plotting to the Bluebeam PDF printer turns all text into vectors unless configured otherwise. Text in embedded objects (e.g. Excel tables) cannot be converted; only OCR (Revu eXtreme) recovers it. — [Bluebeam: AutoCAD PDFs don't contain searchable text](https://support.bluebeam.com/revu/troubleshooting/pdfs-dont-contain-searchable-text.html)
- Revit uses raster printing by default for views with shading or fills. Users and Autodesk support recommend raster processing to fix missing hidden lines and inconsistent line weights. Raster output loses both vector geometry and a text layer. — [Autodesk forum: print as PDF rasterizes entire sheet](https://forums.autodesk.com/t5/revit-architecture-forum/print-as-pdf-rasterizes-entire-sheet/td-p/7142611); [Autodesk support: line weights inconsistent with vector](https://autodesk.com/support/technical/article/Line-weights-appear-inconsistent-when-printing-to-PDF-with-vector-in-Revit)
- A practitioner pipeline for 4,700 engineering PDFs described CAD exports as having extractable text and older drawings as scanned images. Its design: try PyMuPDF text first, and if empty, render the page and send it to a vision model. — [Towards Data Science: 4 weeks to 45 minutes](https://towardsdatascience.com/from-4-weeks-to-45-minutes-designing-a-document-extraction-system-for-4700-pdfs/)

### Inferences
- For UK small-works bids (PDF only, often council planning sets), expect three kinds of sheet: (a) vector with a real text layer (common from Revit, ArchiCAD and Vectorworks with TrueType fonts); (b) vector geometry with outlined or SHX text, sometimes with hidden comments; (c) raster: scans, raster-processed Revit views, or planning-portal re-renders. A per-page check (character count vs vector path count vs image coverage) should route each page. Text converters only help with (a).
- UK planning portals often re-save or watermark uploads. That may flatten text, but I found no source to confirm it.

### Gaps
- No survey or statistic on the share of architect PDFs with a real text layer, either UK or global. A sample of public council planning drawings could measure it (characters per page, presence of SHX comment annotations, image-only pages).
- No ArchiCAD or Vectorworks export docs were checked on text-as-text vs text-as-outline.

## Which methods recover dimensions and measurements reliably?

### Takeaway
Reliable measurement comes from geometry plus a confirmed scale, not from text. Vector-snapping take-off tools (Bluebeam, Togal, Kreo, PlanSwift-style) calibrate the scale from a known length and measure the vector lines. Coordinate-aware text extraction can pair dimension strings with nearby dimension lines. Vision LLMs read printed text well (about 0.95 on drawing OCR QA) but count symbols poorly (about 0.40–0.55). They need tools and human checks for quantities.

### Cited Findings
- Bluebeam Revu: calibrate the scale from a known length, because scaling sometimes happens during PDF creation. "Snap to Content" snaps only to vector content, not to images or scans. Separate X and Y scales are possible. — [Bluebeam: Set page scales](https://support.bluebeam.com/es/user-manual/menus/tools/set-page-scale.html); [Bluebeam Calibrate](https://support.bluebeam.com/online-help/revu-mac-2/Content/RevuHelp/Menus/Tools/Measure/Calibrate--MV.htm); [Novedge Bluebeam snap tip](https://novedge.com/blogs/design-news/bluebeam-tip-calibrate-snap-settings-for-precise-takeoffs)
- Togal.AI works on both vector and raster PDFs. Vector files give line data that enables snap-to-corner. The AI finds the lines that bound rooms and lists areas. Docs stress setting the scale correctly before the automated take-off. Togal's own 98% accuracy claim is unverified vendor marketing. — [Togal help: supported file types](https://help.togal.ai/en/articles/15396922-supported-file-types); [Togal help: AI area and wall detection](https://help.togal.ai/en/articles/15602901-ai-powered-area-and-wall-detection); [Togal blog on accuracy](https://togal.ai/blog/ai-blueprint-reading-accuracy)
- An integration partner's note on Togal says a wrong scale causes errors, and advises checking a known length before processing. — [eTakeoff KB: Togal overview](https://etakeoff.happyfox.com/kb/article/410-01-togal-ai-overview)
- Kreo claims AI scale detection on vector drawings and support for PDF, CAD and images. Its take-off page also describes setting the scale by hand, so sources conflict. No public detail on how its scale detection works. — [Kreo](https://kreo.net); [Kreo construction take-off page](https://www.kreo.net/construction-takeoff-software)
- Beam AI is described as a managed service: AI take-off plus human expert QA, with quantities in 24–72 hours. A comparison site claims 95–99% accuracy for top tools on clean vector PDFs (not independently verified). — [Nomic: best AI for quantity takeoff](https://www.nomic.ai/compare/best-ai-for-quantity-takeoff)
- Esri ArcGIS "Extract Floor Plan Features From PDF" reads vector linework directly, with stroke colour, width and PDF layer where present. From raster it traces pixel lines. Text comes from PDF text objects, or by OCR with a confidence score. Text is output as points at each text item's centre. Text crossing walls leaves gaps. Manual clean-up is usually needed. — [Esri: Extract floor plan features from PDFs](https://doc.esri.com/en/arcgis-pro/latest/help/data/indoors/extract-floor-plan-features-from-pdfs.html)
- VectorGraphNET (arXiv 2410.01336) converts PDF drawings to SVG, builds a graph of vector entities and segments them with graph attention. It reports state-of-the-art weighted F1 on FloorplanCAD. It argues that vector methods scale better than vision methods. — [VectorGraphNET](https://arxiv.org/html/2410.01336v1)
- FloorplanVLM (arXiv 2602.06507) recasts floor-plan vectorisation as sequence generation with a Qwen2.5-VL base. SALI-FP (arXiv 2609.25615) is an evidence-gated multimodal pipeline that outputs reviewable semantic maps, vectors and relation records, audited on 11,534 plans. — [FloorplanVLM](https://arxiv.org/html/2602.06507); [SALI-FP](https://arxiv.org/pdf/2609.25615)
- AECV-Bench (arXiv 2601.04819, Jan 2026) tests multimodal models on 120 floor plans (counting doors, windows, bedrooms, toilets) and on 192 drawing-grounded QA pairs. OCR and text extraction is the strongest area (up to 0.95). Spatial reasoning is moderate. Symbol counting is weakest ("often 0.40–0.55", with large proportional errors). The authors' conclusion: models work as document assistants but "lack robust drawing literacy". They recommend tool-augmented, human-in-the-loop workflows. — [AECV-Bench](https://arxiv.org/abs/2601.04819)
- The open-source "floorplan-dimractor" uses PyMuPDF and pdfplumber to pull dimension text from PDFs and normalise its formats. That covers the text step, not geometry. — [floorplan-dimractor listing](https://awesome.ecosyste.ms/projects/github.com%2Fjasoncobra3%2Ffloorplan-dimractor)
- For rotated text, the workaround is to group characters by the rotation in their transform matrix, then rebuild each group separately (PDFBox fix; pdfminer docs on rotated characters). — [PDFBOX-4371](https://issues.apache.org/jira/browse/PDFBOX-4371); [pdfminer.six topics](https://pdfminersix.readthedocs.io/en/latest/topic/index.html)

### Inferences
- The strongest pipeline for vector sheets is coordinate-aware. (1) Extract characters with bbox and rotation (PyMuPDF `get_text("rawdict")` or pdfplumber chars). (2) Extract vector paths (lines, hatches, fills). (3) Pair each dimension string with the nearest parallel dimension line and its ticks. (4) Check the stated figure against the measured line length times the scale. Agreement gives a sourced quantity (project rule 4); a mismatch becomes a question. This inference rests on the Esri, VectorGraphNET and Bluebeam approaches. I found no paper that validates this exact pairing.
- Scale: read the stated scale from text, then confirm it against a known dimension or a scale bar measured in vector space. Never trust page size alone, since sheets may be printed "fit to page". Bluebeam's own advice to calibrate supports this.
- Vision LLMs on page images suit reading text, labels and schedules and finding what to measure. They do not suit counting or measuring without tools, per the AECV-Bench gradient.
- Raster sheets: OCR plus a vision model gives text. Measurement needs a pixel scale calibrated from a known dimension. Expect lower confidence, so mark results as such.

### Gaps
- No public benchmark specifically tests reading dimensions or quantities from drawings, and none compares a vision LLM against vector measurement.
- PlanSwift's method was not researched in detail. It is widely known as manual point-and-click with scale calibration, but no source was fetched here.
- Commercial tools' internal methods (Togal, Kreo, Beam) are not public beyond marketing.

## Where does a Markdown converter still help: specs, schedules, NBS clauses, title-block data?

### Takeaway
On text-native documents a Markdown converter is useful and cheap: written specifications (NBS-style clause PDFs), cover letters, design and access statements, and simple tabular schedules with a real text layer. MarkItDown even has spec-numbering handling. It is weak on dense or ruled tables and gives no structure for title blocks. Use it as a first-pass text source and keep coordinate extraction for drawings.

### Cited Findings
- MarkItDown has explicit handling for MasterFormat-style partial clause numbering (".1" lines merged with the following text). This shows it was tuned on specification documents. — [MarkItDown `_pdf_converter.py`](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- Its table detection works on word alignment (2+ aligned columns, at least 20% table rows), not ruling lines. Unused table helpers in the file cap tables at 3–10 columns. — [same source](https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py)
- AECV-Bench: text-centric document QA on drawings is strong for multimodal models (OCR up to 0.95). Reading title-block-type text from images is therefore feasible. — [AECV-Bench](https://arxiv.org/abs/2601.04819)
- Vendor view: general parsers handle standard tables and key-value fields well. — [LlamaIndex](https://www.llamaindex.ai/insights/best-ai-for-engineering-drawings)
- Text inside embedded objects (e.g. an Excel door schedule pasted into AutoCAD) does not become text in the PDF without OCR. — [Bluebeam](https://support.bluebeam.com/revu/troubleshooting/pdfs-dont-contain-searchable-text.html)
- Sources recommend layout-model tools (Docling, Marker) when document structure must survive conversion. — [Unstract: PDF to Markdown comparison 2026](https://unstract.com/blog/why-pdf-to-markdown-ocr-fails-for-ai-document-processing/); [Extend: PDF to Markdown for LLM pipelines](https://www.extend.ai/resources/pdf-to-markdown-llm-pipelines)

### Inferences
- Good fits: NBS or written specs, structural engineer's notes, design and access statements, planning decision notices, and conditions. These are text-first PDFs where reading order matters and geometry does not.
- Partial fit: door and window schedules on a separate schedule sheet with real text. Columns may come out as a pipe table if they are well aligned. Check row counts against the drawing tags. Schedules drawn as AutoCAD tables with SHX text, or embedded as images, will fail.
- Title blocks: text may come out, but the fields (drawing number, revision, scale, status) are not labelled. A coordinate-aware read of the bottom-right region, or a vision read of a crop, is more reliable.
- A cheap triage use: run a text dump per page. An empty or tiny result marks the page as outlined or raster and routes it to vision or OCR.

### Gaps
- No source tested MarkItDown on NBS Chorus exports or UK door and window schedules specifically.
- No UK-specific source on how architects export schedules (Revit schedule sheets vs Excel attachments) was found.
