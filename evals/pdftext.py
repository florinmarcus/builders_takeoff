"""Text from one PDF page, with the standard library only (W1.16, ADR 0017).

Enough for the text layer of CAD drawings: objects found by scanning (so a broken xref or a bad /Length does not
stop us), object streams, FlateDecode, and the text operators Tj, TJ, ' and ". Fonts with a /ToUnicode map are
decoded through it; others are read as single bytes. A scanned page has no text operators: page_text returns ''.
"""
from __future__ import annotations

import re
import zlib
from pathlib import Path

_OBJ_RE = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")
_SKIP_RE = re.compile(rb"(?:[ \t\r\n\f\x00]+|%[^\r\n]*)*")
# Only these parts of a content stream matter for text: text blocks, form calls and font choices. Drawings are
# mostly line work; skipping it before parsing is what keeps a big CAD sheet fast.
_TEXT_PARTS = re.compile(rb"(?:(?<=[\s\]\)>])|^)BT(?=\s).*?(?<=\s)ET(?=\s|$)"
                         rb"|/[^\s/\[\]()<>{}%]+\s+Do(?=\s|$)"
                         rb"|/[^\s/\[\]()<>{}%]+\s+[-+\d.]+\s+Tf(?=\s|$)", re.S)
MAX_STREAM = 50 * 1024 * 1024        # a decoded stream is cut here: a small file must not unpack to gigabytes
_STREAM_RE = re.compile(rb"stream\r?\n")


class PdfError(Exception):
    """The file could not be read as a PDF."""


# ---------------------------------------------------------------- a tiny PDF object parser

class Ref:
    __slots__ = ("num",)

    def __init__(self, num: int):
        self.num = num

    def __repr__(self) -> str:
        return f"Ref({self.num})"


class Name(str):
    pass


_DELIM = b"()<>[]{}/%"
_WS = b" \t\r\n\f\x00"


class _Lexer:
    def __init__(self, data: bytes, pos: int = 0):
        self.d, self.i = data, pos

    def _skip(self) -> None:
        """Past white space and comments."""
        self.i = _SKIP_RE.match(self.d, self.i).end()

    def value(self):
        self._skip()
        d, i = self.d, self.i
        if i >= len(d):
            raise PdfError("unexpected end")
        c = d[i:i + 1]
        if d.startswith(b"<<", i):
            self.i += 2
            out = {}
            while True:
                self._skip()
                if self.d.startswith(b">>", self.i):
                    self.i += 2
                    return out
                k = self.value()
                out[str(k)] = self.value()
        if c == b"[":
            self.i += 1
            out = []
            while True:
                self._skip()
                if self.d[self.i:self.i + 1] == b"]":
                    self.i += 1
                    return out
                out.append(self.value())
        if c == b"(":
            return self._literal()
        if c == b"<":
            j = d.index(b">", i)
            self.i = j + 1
            h = re.sub(rb"\s", b"", d[i + 1:j])
            return bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
        if c == b"/":
            j = i + 1
            while j < len(d) and d[j] not in _WS and d[j] not in _DELIM:
                j += 1
            self.i = j
            return Name(re.sub(rb"#([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]), d[i + 1:j]).decode("latin-1"))
        j = i
        while j < len(d) and d[j] not in _WS and d[j] not in _DELIM:
            j += 1
        tok = d[i:j]
        self.i = j
        if re.fullmatch(rb"[+-]?\d+", tok):
            m = re.match(rb"\s+(\d+)\s+R\b", d[j:j + 24])
            if m:
                self.i = j + m.end()
                return Ref(int(tok))
            return int(tok)
        if re.fullmatch(rb"[+-]?\d*\.\d*", tok) and tok not in (b".", b"+.", b"-."):
            return float(tok)
        if tok in (b"true", b"false"):
            return tok == b"true"
        if tok == b"null":
            return None
        if not tok:
            self.i += 1
            return None
        return tok.decode("latin-1")                         # an operator (content streams only)

    def _literal(self) -> bytes:
        d, i = self.d, self.i + 1
        out, depth = bytearray(), 1
        esc = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
        while i < len(d):
            c = d[i]
            if c == 0x5C:                                    # backslash
                i += 1
                c = d[i] if i < len(d) else 0
                if c in esc:
                    out.append(esc[c]); i += 1
                elif 0x30 <= c <= 0x37:
                    m = re.match(rb"[0-7]{1,3}", d[i:i + 3])
                    out.append(int(m.group(), 8) & 0xFF); i += len(m.group())
                elif c in b"\r\n":
                    i += 2 if d[i:i + 2] == b"\r\n" else 1
                else:
                    out.append(c); i += 1
                continue
            if c == 0x28:
                depth += 1
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    self.i = i + 1
                    return bytes(out)
            out.append(c)
            i += 1
        self.i = i
        return bytes(out)


# ---------------------------------------------------------------- the document

class Pdf:
    def __init__(self, data: bytes):
        if not data.lstrip()[:5].startswith(b"%PDF"):
            raise PdfError("not a PDF file")
        self.data = data
        self.objs: dict[int, object] = {}
        self.streams: dict[int, bytes] = {}
        self._scan()

    @classmethod
    def open(cls, path: Path | str) -> "Pdf":
        return cls(Path(path).read_bytes())

    def _scan(self) -> None:
        d = self.data
        for m in _OBJ_RE.finditer(d):                        # later copies win (incremental updates)
            num = int(m.group(1))
            try:
                lx = _Lexer(d, m.end())
                val = lx.value()
            except (PdfError, ValueError, IndexError, RecursionError):
                continue                                     # RecursionError: nesting too deep to be real
            self.objs[num] = val
            lx._skip()
            if isinstance(val, dict) and d.startswith(b"stream", lx.i):
                sm = _STREAM_RE.match(d, lx.i)
                if not sm:
                    continue
                start = sm.end()
                length = val.get("Length")
                end = start + length if isinstance(length, int) else -1
                if not (0 < end <= len(d) and re.match(rb"\s*endstream", d[end:end + 20])):
                    end = d.find(b"endstream", start)        # a bad /Length: find the end instead
                    if end < 0:
                        continue
                self.streams[num] = d[start:end]
        for num, val in list(self.objs.items()):             # objects packed in object streams
            if isinstance(val, dict) and val.get("Type") == "ObjStm":
                try:
                    self._unpack(num, val)
                except (PdfError, ValueError, IndexError, TypeError, KeyError, RecursionError, zlib.error):
                    continue

    def _unpack(self, num: int, head: dict) -> None:
        raw = self.stream(num)
        n, first = int(head["N"]), int(head["First"])
        nums = _Lexer(raw[:first])
        pairs = [(nums.value(), nums.value()) for _ in range(min(n, first // 2 + 1))]
        for onum, off in pairs:
            if onum not in self.objs or isinstance(self.objs[onum], dict) and self.objs[onum].get("Type") == "ObjStm":
                self.objs.setdefault(onum, _Lexer(raw, first + off).value())

    def get(self, v):
        seen = 0
        while isinstance(v, Ref) and seen < 50:
            v = self.objs.get(v.num)
            seen += 1
        return v

    def stream(self, num: int) -> bytes:
        raw = self.streams.get(num, b"")
        head = self.objs.get(num)
        filters = self.get(head.get("Filter")) if isinstance(head, dict) else None
        filters = filters if isinstance(filters, list) else [filters] if filters else []
        for f in filters:
            f = self.get(f)
            if f in ("FlateDecode", "Fl"):
                try:                                         # never more than MAX_STREAM bytes out
                    raw = zlib.decompressobj().decompress(raw, MAX_STREAM)
                except zlib.error:
                    raw = b""
            else:
                raise PdfError(f"stream filter {f} is not supported")
        return raw

    def pages(self) -> list[dict]:
        roots = [v for v in self.objs.values() if isinstance(v, dict) and v.get("Type") == "Catalog"]
        out: list[dict] = []
        if roots:
            self._walk(self.get(roots[-1].get("Pages")), out, {}, 0, set())
        if not out:                                          # no usable tree: pages in file order
            out = [v for v in self.objs.values() if isinstance(v, dict) and v.get("Type") == "Page"]
        return out

    def _walk(self, node, out: list, inherit: dict, depth: int, seen: set) -> None:
        if not isinstance(node, dict) or depth > 30 or id(node) in seen:
            return                                           # seen: a page tree that points back at itself
        seen.add(id(node))
        inh = dict(inherit)
        if "Resources" in node:
            inh["Resources"] = node["Resources"]
        if node.get("Type") == "Pages" or "Kids" in node:
            for kid in self.get(node.get("Kids")) or []:
                self._walk(self.get(kid), out, inh, depth + 1, seen)
        else:
            page = dict(node)
            page.setdefault("Resources", inh.get("Resources"))
            out.append(page)

    def page_count(self) -> int:
        return len(self.pages())

    def page_text(self, page_no: int) -> str:
        pages = self.pages()
        if not 1 <= page_no <= len(pages):
            raise PdfError(f"page {page_no} not in the file ({len(pages)} pages)")
        page = pages[page_no - 1]
        return self._text(self._contents(page), self.get(page.get("Resources")) or {}, 0)

    def _contents(self, holder: dict) -> bytes:
        c = holder.get("Contents")
        refs = c if isinstance(c, list) else [c]
        out = b""
        for r in refs:
            if isinstance(r, Ref):
                try:
                    out += self.stream(r.num) + b"\n"
                except PdfError:
                    continue
        return out

    # ------------------------------------------------------------ fonts and text

    def _font_map(self, font: dict) -> tuple[dict[bytes, str], int]:
        """ToUnicode map (code bytes to text) and the code width in bytes."""
        tu = font.get("ToUnicode")
        cmap: dict[bytes, str] = {}
        width = 2 if self.get(font.get("Subtype")) == "Type0" else 1
        if isinstance(tu, Ref):
            try:
                cmap, width = _parse_cmap(self.stream(tu.num), width)
            except (PdfError, ValueError, IndexError):
                pass
        return cmap, width

    def _text(self, content: bytes, res: dict, depth: int) -> str:
        fonts = self.get(res.get("Font")) or {}
        xobjs = self.get(res.get("XObject")) or {}
        maps: dict[str, tuple[dict, int]] = {}
        out: list[str] = []
        content = b"\n".join(m.group() for m in _TEXT_PARTS.finditer(content))
        lx = _Lexer(content)
        stack: list = []
        cur = ({}, 1)
        pos = _Pos()
        while True:
            try:
                lx._skip()
                if lx.i >= len(content):
                    break
                if content.startswith(b"BI", lx.i) and content[lx.i + 2:lx.i + 3] in _WS:
                    j = content.find(b"EI", lx.i)            # inline image: skip its bytes
                    lx.i = len(content) if j < 0 else j + 2
                    continue
                v = lx.value()
            except (PdfError, ValueError, IndexError, RecursionError):
                lx.i += 1
                continue
            if not isinstance(v, str) or isinstance(v, Name):
                stack.append(v)
                continue
            op = v
            nums = [x for x in stack if isinstance(x, (int, float)) and not isinstance(x, bool)]
            if op == "Tf" and len(stack) >= 2 and isinstance(stack[-2], Name):
                name = str(stack[-2])
                if name not in maps:
                    f = self.get(fonts.get(name))
                    maps[name] = self._font_map(f) if isinstance(f, dict) else ({}, 1)
                cur = maps[name]
                if nums:
                    pos.size = abs(nums[-1]) or 1.0
            elif op in ("Tj", "'", '"') and stack and isinstance(stack[-1], bytes):
                if op != "Tj":
                    pos.newline()
                out.append(pos.show(_decode(stack[-1], *cur)))
            elif op == "TJ" and stack and isinstance(stack[-1], list):
                parts = []
                for item in stack[-1]:
                    if isinstance(item, bytes):
                        parts.append(_decode(item, *cur))
                    elif isinstance(item, (int, float)) and item < -200:
                        parts.append(" ")                    # a wide kern is a word gap
                out.append(pos.show("".join(parts)))
            elif op in ("Td", "TD") and len(nums) >= 2:
                pos.move(nums[-2], nums[-1])
            elif op == "T*":
                pos.newline()
            elif op == "Tm" and len(nums) >= 6:
                pos.matrix(nums[-6:])
            elif op == "Do" and stack and isinstance(stack[-1], Name) and depth < 5:
                x = xobjs.get(str(stack[-1]))
                xo = self.get(x)
                if isinstance(x, Ref) and isinstance(xo, dict) and xo.get("Subtype") == "Form":
                    try:
                        sub = self.stream(x.num)
                    except PdfError:
                        sub = b""
                    out.append("\n" + self._text(sub, self.get(xo.get("Resources")) or res, depth + 1) + "\n")
                    pos.newline()
            stack = []
        return re.sub(r"[ \t]+", " ", "".join(out))


class _Pos:
    """Where the next glyphs go, roughly: enough to tell 'same word', 'same line' and 'new line' apart.

    Glyph widths are not read; a glyph is taken as 0.55 of the font size wide, which is close for digits."""

    WIDTH = 0.55

    def __init__(self):
        self.size = 1.0
        self.m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)              # the line matrix
        self.last = 0                                          # glyphs shown since the line matrix was set
        self.sep = ""                                          # what goes before the next glyphs

    def _judge(self, dx: float, dy: float) -> None:
        s = self.size
        if abs(dy) > 0.4 * s:
            self.sep = "\n"
            return
        gap = dx - self.last * self.WIDTH * s
        if self.last == 0 and dx == 0:
            self.sep = self.sep or ""
        elif -0.3 * s <= gap <= 0.35 * s:
            self.sep = self.sep if self.sep == "\n" else ""
        elif 0.35 * s < gap <= 3 * s:
            self.sep = self.sep if self.sep == "\n" else " "
        else:
            self.sep = "\n"

    def move(self, tx: float, ty: float) -> None:
        a, b, c, d, e, f = self.m
        self.m = (a, b, c, d, e + tx * a + ty * c, f + tx * b + ty * d)
        self._judge(tx, ty)
        self.last = 0

    def matrix(self, m: list) -> None:
        a, b, c, d, e, f = self.m
        det = a * d - b * c
        if abs(det) < 1e-12:
            self.sep = "\n"
        else:
            ux, uy = m[4] - e, m[5] - f                        # the move, in the old text space
            dx, dy = (ux * d - uy * c) / det, (uy * a - ux * b) / det
            same_dir = abs(m[0] * b - m[1] * a) < 1e-6 * (abs(a) + abs(b) + 1) * (abs(m[0]) + abs(m[1]) + 1)
            if same_dir:
                self._judge(dx, dy)
            else:
                self.sep = "\n"
        self.m = tuple(float(x) for x in m)
        self.last = 0

    def newline(self) -> None:
        self.sep = "\n"
        self.last = 0

    def show(self, text: str) -> str:
        out = self.sep + text
        self.sep = ""
        self.last += len(text)
        return out


def _decode(b: bytes, cmap: dict, width: int) -> str:
    if not cmap:
        if width == 2:
            return b.decode("utf-16-be", errors="ignore")
        return b.decode("latin-1")
    out, i = [], 0
    while i < len(b):
        for w in (width, 1, 2, 3, 4):
            code = b[i:i + w]
            if code in cmap:
                out.append(cmap[code])
                i += w
                break
        else:
            out.append("")
            i += width
    return "".join(out)


def _hex_text(h: bytes) -> str:
    return bytes.fromhex(h.decode()).decode("utf-16-be", errors="ignore")


def _parse_cmap(data: bytes, width: int) -> tuple[dict[bytes, str], int]:
    cmap: dict[bytes, str] = {}
    for m in re.finditer(rb"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>", data):
        width = len(m.group(1)) // 2
        break
    m = re.search(rb"begincodespacerange\s*<([0-9a-fA-F]+)>", data)
    if m:
        width = len(m.group(1)) // 2
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for src, dst in re.findall(rb"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]*)>", block):
            cmap[bytes.fromhex(src.decode())] = _hex_text(dst)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for lo, hi, dst in re.findall(rb"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*(<[0-9a-fA-F]*>|\[[^\]]*\])", block):
            a, z, n = int(lo, 16), int(hi, 16), len(lo) // 2
            if z - a > 65535:
                continue
            if dst.startswith(b"["):
                for k, d in enumerate(re.findall(rb"<([0-9a-fA-F]*)>", dst)):
                    cmap[(a + k).to_bytes(n, "big")] = _hex_text(d)
            else:
                base = dst[1:-1]
                start = int(base, 16) if base else 0
                for k in range(z - a + 1):
                    v = start + k
                    cmap[(a + k).to_bytes(n, "big")] = v.to_bytes(max(2, len(base) // 2), "big").decode(
                        "utf-16-be", errors="ignore")
    return cmap, width


def page_text(path: Path | str, page_no: int) -> str:
    """The text on one page (1-based). '' when the page has no text layer."""
    return Pdf.open(path).page_text(page_no)
