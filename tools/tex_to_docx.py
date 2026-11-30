"""Convierte el artículo LaTeX (IEEEtran) a Word con dos columnas.

Uso: python tools/tex_to_docx.py paper/articulo_ieee_es.tex paper/articulo_ieee_es.docx es paper/figures/es
Requiere python-docx y pandoc (para las ecuaciones).
"""
import re, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import parse_xml, OxmlElement

SRC = sys.argv[1]
OUT = sys.argv[2]
LANG = sys.argv[3]
FIGDIR = sys.argv[4]
import os, subprocess, tempfile
FONT = "Times New Roman"
NB = "\u00a0"
tex = open(SRC, encoding="utf8").read()

# ---------- referencias y etiquetas ----------
bibkeys = re.findall(r"\\bibitem\{([^}]+)\}", tex)
bibnum = {k: i + 1 for i, k in enumerate(bibkeys)}
ROM = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
labels = {}
tcount = fcount = 0
for env, body in re.findall(r"\\begin\{(table|figure\*?)\}(.*?)\\end\{(?:table|figure\*?)\}", tex, re.S):
    lab = re.search(r"\\label\{([^}]+)\}", body).group(1)
    if env == "table":
        labels[lab] = ROM[tcount]; tcount += 1
    else:
        fcount += 1; labels[lab] = str(fcount)
eqn = 0

# ---------- documento base ----------
doc = Document()
st = doc.styles
for s in st:
    el = s.element
    for tag in ("w:color",):
        for c in el.iter(qn(tag)):
            for a in list(c.attrib):
                if "theme" in a: del c.attrib[a]
            c.set(qn("w:val"), "000000")
    for b in el.iter(qn("w:pBdr")):
        b.getparent().remove(b)
normal = st["Normal"]
normal.font.name = FONT; normal.font.size = Pt(10)
rpr = normal.element.get_or_add_rPr()
rf = rpr.find(qn("w:rFonts"))
for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
    rf.set(qn(a), FONT)
for a in list(rf.attrib):
    if "Theme" in a: del rf.attrib[a]
normal.font.color.rgb = RGBColor(0, 0, 0)
pf = normal.paragraph_format
pf.space_after = Pt(0); pf.space_before = Pt(0); pf.line_spacing = 1.0
pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
# Titulos de Word: mismas fuentes, negro
for name, size, bold, ital, caps in [("Heading 1", 10, False, False, True), ("Heading 2", 10, False, True, False), ("Title", 24, False, False, False)]:
    s = st[name]
    s.font.name = FONT; s.font.size = Pt(size); s.font.bold = bold; s.font.italic = ital
    s.font.small_caps = caps; s.font.color.rgb = RGBColor(0, 0, 0)
    r = s.element.get_or_add_rPr().find(qn("w:rFonts"))
    if r is None:
        r = OxmlElement("w:rFonts"); s.element.get_or_add_rPr().append(r)
    for a in list(r.attrib): del r.attrib[a]
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"): r.set(qn(a), FONT)
    s.paragraph_format.keep_with_next = True
st["Heading 1"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st["Heading 1"].paragraph_format.space_before = Pt(8)
st["Heading 1"].paragraph_format.space_after = Pt(4)
st["Heading 2"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
st["Heading 2"].paragraph_format.space_before = Pt(5)
st["Heading 2"].paragraph_format.space_after = Pt(3)
st["Title"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st["Title"].paragraph_format.space_after = Pt(10)
for name in ("Heading 1", "Heading 2", "Title"):
    sp = st[name].element.find(qn("w:pPr"))

sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
sec.top_margin = Inches(0.75); sec.bottom_margin = Inches(1.0)
sec.left_margin = sec.right_margin = Inches(0.625)
COLW = (8.5 - 1.25 - 0.25) / 2  # pulgadas

# ---------- texto en linea ----------
def math_runs(m):
    out = []
    m = m.strip()
    i = 0
    while i < len(m):
        if m.startswith("\\tilde{", i):
            j = m.index("}", i); out.append(("{}\u0303".format(m[i+7:j]), "i")); i = j + 1; continue
        if m.startswith("\\mathrm{", i):
            j = m.index("}", i); out.append((m[i+8:j], "")); i = j + 1; continue
        c = m[i]
        if c in "_^":
            kind = "sub" if c == "_" else "sup"
            if m[i+1] == "{":
                j = m.index("}", i); t = m[i+2:j]; i = j + 1
            else:
                t = m[i+1]; i += 2
            out.append((t, "i" + kind)); continue
        if c == "-":
            out.append(("\u2212", "")); i += 1; continue
        out.append((c, "i" if c.isalpha() else "")); i += 1
    return out

def cites(keys):
    ns = sorted(bibnum[k.strip()] for k in keys.split(","))
    return ", ".join("[%d]" % n for n in ns)

def plain(s):
    s = s.replace("~\\%", NB + "%").replace("\\%", "%").replace("\\&", "&")
    s = s.replace("``", "\u201c").replace("''", "\u201d")
    s = s.replace("\\par", "").replace("\\\\", " ").replace("\\_", "_")
    s = s.replace("~", NB)
    s = re.sub(r"\s+", " ", s)
    return s

TOK = re.compile(r"\\texttt\{([^}]*)\}|\\cite\{([^}]+)\}|\\ref\{([^}]+)\}|\\emph\{([^}]*)\}|\\textit\{([^}]*)\}|\\url\{([^}]*)\}|\$([^$]+)\$")
def runs_of(s):
    """devuelve lista de (texto, flags)"""
    out = []; pos = 0
    for m in TOK.finditer(s):
        out.append((plain(s[pos:m.start()]), ""))
        if m.group(1) is not None: out.append((m.group(1).replace("\\_", "_"), "m"))
        elif m.group(2): out.append((cites(m.group(2)), ""))
        elif m.group(3): out.append((labels[m.group(3)], ""))
        elif m.group(4) is not None: out.append((plain(m.group(4)), "i"))
        elif m.group(5) is not None: out.append((plain(m.group(5)), "i"))
        elif m.group(6): out.append((m.group(6), ""))
        elif m.group(7): out.extend(math_runs(m.group(7)))
        pos = m.end()
    out.append((plain(s[pos:]), ""))
    return [(t, f) for t, f in out if t]

def add_runs(p, s, size=None, bold=False, italic=False):
    for t, f in runs_of(s):
        r = p.add_run(t)
        if size: r.font.size = Pt(size)
        if bold: r.bold = True
        if italic or "i" in f: r.italic = True
        if "sub" in f: r.font.subscript = True
        if "sup" in f: r.font.superscript = True
        if "m" in f.replace("sup", ""):
            r.font.name = "Courier New"; r.font.size = Pt((size or 10) - 1)
    return p

def para(s, indent=True):
    p = doc.add_paragraph()
    if indent: p.paragraph_format.first_line_indent = Pt(10)
    s = s.strip()
    add_runs(p, s)
    return p

# ---------- ecuaciones (OMML) ----------
M = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
def mr(t, plain_=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain_ else ""
    return '<m:r>%s<m:t xml:space="preserve">%s</m:t></m:r>' % (sty, t)
def ssub(b, s): return "<m:sSub><m:e>%s</m:e><m:sub>%s</m:sub></m:sSub>" % (b, s)
def ssubsup(b, s, u): return "<m:sSubSup><m:e>%s</m:e><m:sub>%s</m:sub><m:sup>%s</m:sup></m:sSubSup>" % (b, s, u)
def frac(n, d): return "<m:f><m:num>%s</m:num><m:den>%s</m:den></m:f>" % (n, d)
def absd(e): return '<m:d><m:dPr><m:begChr m:val="|"/><m:endChr m:val="|"/></m:dPr><m:e>%s</m:e></m:d>' % e
def acc(e): return '<m:acc><m:accPr><m:chr m:val="\u0303"/></m:accPr><m:e>%s</m:e></m:acc>' % e

import zipfile as _z
_eqs = re.findall(r"\\begin\{equation\}(.*?)\\end\{equation\}", tex, re.S)
_md = tempfile.mktemp(suffix=".md"); _dx = tempfile.mktemp(suffix=".docx")
open(_md, "w").write("\n\n".join("$$" + e.strip() + "$$" for e in _eqs))
subprocess.run(["pandoc", _md, "-o", _dx], check=True)
_x = _z.ZipFile(_dx).read("word/document.xml").decode("utf8")
EQ = re.findall(r"<m:oMath>(.*?)</m:oMath>", _x, re.S)
assert len(EQ) == 2
def equation():
    global eqn
    p = doc.add_paragraph()
    w = Inches(COLW)
    p.paragraph_format.tab_stops.add_tab_stop(int(w / 2), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(w, WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
    p.add_run("\t")
    p._p.append(parse_xml('<m:oMath %s>%s</m:oMath>' % (M, EQ[eqn])))
    eqn += 1
    p.add_run("\t(%d)" % eqn)

# ---------- tablas ----------
def set_cell_border(cell, **kw):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for edge, sz in kw.items():
        e = OxmlElement("w:" + edge)
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
        b.append(e)

def caption_table(text, num):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.keep_with_next = True
    r = p.add_run(("Tabla " if LANG == "es" else "Table ") + num); r.font.size = Pt(8); r.font.small_caps = True
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4); p.paragraph_format.keep_with_next = True
    for t, f in runs_of(text):
        r = p.add_run(t); r.font.size = Pt(8); r.font.small_caps = True

def table(body):
    cap = re.search(r"\\caption\{(.*?)\}\s*\n", body).group(1)
    lab = re.search(r"\\label\{([^}]+)\}", body).group(1)
    caption_table(cap, labels[lab])
    spec = re.search(r"\\begin\{tabular\}\{(.*?)\}\n", body).group(1)
    widths = [float(x) for x in re.findall(r"p\{([\d.]+)cm\}", spec)]
    widths = {"tab:comparativo": [2.2, 3.0, 3.3], "tab:calidad": [5.2, 3.0],
              "tab:composicion": [3.4, 1.5, 1.5, 2.1], "tab:sintetica": [3.0, 1.0, 1.0, 1.0, 0.9, 1.2],
              "tab:kpi": [3.6, 1.4, 1.4, 1.6], "tab:comparison": [2.2, 3.0, 3.3], "tab:quality": [4.4, 3.8],
              "tab:overlap": [3.6, 1.6, 1.4, 1.6], "tab:synthetic": [3.0, 1.0, 1.0, 1.0, 0.9, 1.2],
              "tab:revenue": [2.8, 1.3, 1.3, 1.3, 1.5]}.get(lab) or [8.2 / len(widths or [1])] * len(widths or [1])
    aligns = re.sub(r"@\{\}|>\{[^}]*\}|p\{[^}]*\}", lambda m: "p" if m.group(0).startswith("p") else "", spec)
    inner = body.split("\\toprule")[1].split("\\bottomrule")[0]
    head, rest = inner.split("\\midrule")
    rows = [head] + [r for r in rest.split("\\\\") if r.strip()]
    rows = [[c.strip() for c in r.replace("\\\\", "").split("&")] for r in rows]
    # el & escapado en celdas no aparece aqui, pero \& en texto si: proteger
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); t._tbl.tblPr.append(lay)
    tblPr = t._tbl.tblPr
    mar = parse_xml('<w:tblCellMar xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:left w:w="57" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar>')
    tblPr.append(mar)
    for i, row in enumerate(rows):
        for j, txt in enumerate(row):
            c = t.cell(i, j)
            p = c.paragraphs[0]
            p.paragraph_format.first_line_indent = 0
            a = aligns[j] if j < len(aligns) else "l"
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if a == "r" else WD_ALIGN_PARAGRAPH.LEFT
            add_runs(p, txt, size=8)
            if widths:
                c.width = Inches(widths[j] / 2.54)
            if i == 0: set_cell_border(c, top=8, bottom=4)
            if i == len(rows) - 1: set_cell_border(c, bottom=8)
    if widths:
        grid = t._tbl.tblGrid
        for g, wcm in zip(grid.findall(qn("w:gridCol")), widths):
            g.set(qn("w:w"), str(int(wcm / 2.54 * 1440)))
    sp = doc.add_paragraph(); sp.paragraph_format.space_after = Pt(4)
    for r in sp.runs: pass

def set_cols(n):
    sec = doc.add_section(WD_SECTION.CONTINUOUS)
    cols = sec._sectPr.xpath("./w:cols")
    c = cols[0] if cols else OxmlElement("w:cols")
    if not cols: sec._sectPr.append(c)
    c.set(qn("w:num"), str(n)); c.set(qn("w:space"), str(int(0.25 * 1440)))


def figure(body, wide=False):
    lab = re.search(r"\\label\{([^}]+)\}", body).group(1)
    cap = re.search(r"\\caption\{(.*?)\}\s*\n", body).group(1)
    name = re.search(r"\\includegraphics\[[^]]*\]\{([^}]+)\}", body).group(1)
    stem = os.path.splitext(name)[0]
    img = os.path.join(FIGDIR, stem + ".png")
    if not os.path.exists(img):
        raise FileNotFoundError(img)
    if wide:
        set_cols(1)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.keep_with_next = True
    p.paragraph_format.first_line_indent = 0
    p.add_run().add_picture(img, width=Inches(7.0 if wide else COLW))
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(6); p.paragraph_format.first_line_indent = 0
    r = p.add_run("Fig. %s. " % labels[lab]); r.font.size = Pt(8)
    add_runs(p, cap, size=8)
    if wide:
        set_cols(2)

# ---------- titulo y autores (una columna) ----------
title = re.search(r"\\title\{(.*?)\}\n", tex).group(1)
p = doc.add_paragraph(title, style="Title")
authors = re.findall(r"\\IEEEauthorblockN\{(.*?)\}\s*\\IEEEauthorblockA\{(.*?)\}", tex, re.S)
at = doc.add_table(rows=1, cols=len(authors)); at.alignment = WD_TABLE_ALIGNMENT.CENTER
for j, (n, a) in enumerate(authors):
    c = at.cell(0, j)
    p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(n); r.font.size = Pt(11)
    for line in a.split("\\\\"):
        p = c.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line.strip()); r.italic = True; r.font.size = Pt(10)
doc.add_paragraph().paragraph_format.space_after = Pt(6)

# ---------- cuerpo a dos columnas ----------
new = doc.add_section(WD_SECTION.CONTINUOUS)
cols = new._sectPr.xpath("./w:cols")
c = cols[0] if cols else OxmlElement("w:cols")
if not cols: new._sectPr.append(c)
c.set(qn("w:num"), "2"); c.set(qn("w:space"), str(int(0.25 * 1440)))

# resumen y palabras clave
if LANG == "es":
    items = [("Resumen", re.search(r"\\textit\{Resumen:\}(.*?)\\par\}", tex, re.S).group(1)),
             ("Palabras clave", re.search(r"\\textit\{Palabras clave:\}(.*?)\\par\}", tex, re.S).group(1))]
    body = tex.split("\\vspace{0.4\\baselineskip}")[1].split("\\begin{thebibliography}")[0]
else:
    items = [("Abstract", re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S).group(1)),
             ("Index Terms", re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", tex, re.S).group(1))]
    body = tex.split("\\end{IEEEkeywords}")[1].split("\\begin{thebibliography}")[0]
for lab, txt in items:
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(6)
    r = p.add_run(lab + ": "); r.bold = True; r.italic = True; r.font.size = Pt(9)
    add_runs(p, txt.strip(), size=9, bold=True)

blocks = re.split(r"(\\begin\{(?:table|figure\*?|equation)\}.*?\\end\{(?:table|figure\*?|equation)\})", body, flags=re.S)
sn = 0; ssn = 0; prev_eq = False; after_eq = False
for blk in blocks:
    if blk.startswith("\\begin{table}"): table(blk); prev_eq = False; continue
    if blk.startswith("\\begin{figure*}"): figure(blk, wide=True); prev_eq = False; continue
    if blk.startswith("\\begin{figure}"): figure(blk); prev_eq = False; continue
    if blk.startswith("\\begin{equation}"): equation(); prev_eq = True; continue
    after_eq = prev_eq and not blk.startswith("\n\n")
    buf = []
    def flush():
        global after_eq
        if buf:
            para(" ".join(buf), indent=not after_eq); buf.clear(); after_eq = False
    for ln in blk.split("\n"):
        m1 = re.match(r"\\section\{(.*)\}", ln); m2 = re.match(r"\\subsection\{(.*)\}", ln)
        m0 = re.match(r"\\section\*\{(.*)\}", ln)
        if m0:
            flush(); doc.add_paragraph(m0.group(1), style="Heading 1"); continue
        if m1:
            flush(); sn += 1; ssn = 0
            doc.add_paragraph("%s. %s" % (ROM[sn-1], m1.group(1)), style="Heading 1"); continue
        if m2:
            flush(); ssn += 1
            doc.add_paragraph("%s. %s" % ("ABCDEFGH"[ssn-1], m2.group(1)), style="Heading 2"); continue
        if not ln.strip():
            flush(); continue
        buf.append(ln)
    flush()
    prev_eq = False

# ---------- referencias ----------
doc.add_paragraph("Referencias" if LANG == "es" else "References", style="Heading 1")
bib = re.split(r"\\begin\{thebibliography\}\{\d+\}", tex)[1].split("\\end{thebibliography}")[0]
items = re.split(r"\\bibitem\{[^}]+\}", bib)[1:]
for i, it in enumerate(items, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Pt(22); p.paragraph_format.first_line_indent = Pt(-22)
    p.paragraph_format.tab_stops.add_tab_stop(Pt(22))
    p.paragraph_format.space_after = Pt(1)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run("[%d]\t" % i); r.font.size = Pt(8)
    add_runs(p, it.strip(), size=8)

doc.core_properties.author = "Johan Sebastián Gutiérrez Pérez"
doc.core_properties.title = plain(title)
import datetime as _dt
doc.core_properties.comments = ""
doc.core_properties.last_modified_by = "Johan Sebastián Gutiérrez Pérez"
doc.core_properties.created = _dt.datetime.now()
doc.core_properties.modified = _dt.datetime.now()
doc.core_properties.revision = 1
doc.save(OUT)
print("ok", OUT)
