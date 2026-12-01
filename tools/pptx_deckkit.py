# -*- coding: utf-8 -*-
"""Helpers for editing the field decks in their own visual language (RTL Hebrew)."""
import copy, re
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
CARD = RGBColor(0xFA, 0xF8, 0xF2)
SOFT = RGBColor(0x7C, 0x93, 0xAE)
BLUE = RGBColor(0x2E, 0x6D, 0xB4)
GREEN = RGBColor(0x3B, 0x7D, 0x4F)
RED = RGBColor(0xC0, 0x39, 0x2B)
AMBER = RGBColor(0xB7, 0x79, 0x1F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALEBLUE = RGBColor(0xE6, 0xEE, 0xF7)
PALEYEL = RGBColor(0xFD, 0xF3, 0xD6)
CODE_KW = RGBColor(0xF2, 0xC1, 0x4E)
CODE_TX = RGBColor(0xF3, 0xF0, 0xE7)
CODE_CM = RGBColor(0x9F, 0xB8, 0xD0)
CODE_NUM = RGBColor(0x9E, 0xD3, 0x9A)
CODE_FN = RGBColor(0x8C, 0xB8, 0xE8)

KW = {'from', 'import', 'while', 'True', 'False', 'if', 'else', 'elif', 'for', 'in', 'def', 'return'}


def P(v):
    return Pt(v)


def _font(run, size, bold, color, face='Arial', lang='he-IL'):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.color.rgb = color
    f.name = face
    rPr = run._r.get_or_add_rPr()
    rPr.set("lang", "en-US" if lang == "he-IL" and not HEB.search(run.text) else lang)
    for tag in ('a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', face)


def _para_dir(p, align='r', rtl=True):
    pPr = p._p.get_or_add_pPr()
    pPr.set('algn', {'r': 'r', 'l': 'l', 'c': 'ctr'}[align])
    pPr.set('rtl', '1' if rtl else '0')


def blank_like(prs, src, title=None):
    """New slide at the end: same background, both frames and the title placeholder of `src`."""
    s = prs.slides.add_slide(src.slide_layout)
    for sh in list(s.shapes):
        sh._element.getparent().remove(sh._element)
    bg = src._element.cSld.find(qn('p:bg'))
    if bg is not None:
        s._element.cSld.insert(0, copy.deepcopy(bg))
    for sh in list(src.shapes)[:3]:
        s.shapes._spTree.append(copy.deepcopy(sh._element))
    if title is not None:
        set_text(list(s.shapes)[2], title)
    return s


def set_text(shape, text):
    """Replace all text of a shape with one string, keeping the first run's formatting."""
    tf = shape.text_frame
    p = tf.paragraphs[0]
    runs = p.runs
    if not runs:
        r = p.add_run()
        r.text = text
    else:
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def replace_in(shape, old, new):
    """Replace text inside runs (run-level, keeps formatting). Returns count."""
    n = 0
    if not shape.has_text_frame:
        return 0
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if old in r.text:
                r.text = r.text.replace(old, new)
                n += 1
    return n


def replace_everywhere(slide, old, new):
    n = 0
    for sh in slide.shapes:
        n += replace_in(sh, old, new)
        if sh.shape_type == 6:  # group
            for g in sh.shapes:
                n += replace_in(g, old, new)
    return n


def find(slide, text):
    for sh in slide.shapes:
        if sh.has_text_frame and text in sh.text_frame.text:
            return sh
    raise KeyError(text)


def box(slide, x, y, w, h, fill=CARD, line=NAVY, lw=1.5, dash=False, rounded=True, adj=0.08):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                                 P(x), P(y), P(w), P(h))
    if rounded:
        shp.adjustments[0] = adj
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(lw)
        if dash:
            ln = shp.line._get_or_add_ln()
            pd = ln.makeelement(qn('a:prstDash'), {'val': 'dash'})
            ln.append(pd)
    shp.shadow.inherit = False
    shp.text_frame.text = ''
    return shp


def text(slide, x, y, w, h, paras, size=16, bold=False, color=NAVY, align='r', rtl=True,
         face='Arial', anchor='t', spacing=None):
    """paras: list of items. item = str | list of runs | dict(t=..., size=, bold=, color=, align=)
    run = str | (str, {'bold':..,'color':..,'size':..})"""
    tb = slide.shapes.add_textbox(P(x), P(y), P(w), P(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for side in ('margin_left', 'margin_right', 'margin_top', 'margin_bottom'):
        setattr(tf, side, 0)
    tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
    first = True
    for item in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        opts = {}
        if isinstance(item, dict):
            opts = item
            runs = item['t']
        else:
            runs = item
        if isinstance(runs, str):
            runs = [runs]
        _para_dir(p, opts.get('align', align), opts.get('rtl', rtl))
        if spacing or opts.get('space'):
            p.space_after = Pt(opts.get('space', spacing))
        for r in runs:
            ro = {}
            if isinstance(r, tuple):
                r, ro = r
            run = p.add_run()
            run.text = r
            _font(run, ro.get('size', opts.get('size', size)), ro.get('bold', opts.get('bold', bold)),
                  ro.get('color', opts.get('color', color)), ro.get('face', face))
    return tb


def code(slide, x, y, w, h, lines, size=12, pad=12):
    """Navy code panel with simple syntax colouring (LTR)."""
    box(slide, x, y, w, h, fill=NAVY, line=None, adj=0.04)
    tb = slide.shapes.add_textbox(P(x + pad), P(y + pad * 0.8), P(w - 2 * pad), P(h - 1.6 * pad))
    tf = tb.text_frame
    tf.word_wrap = False
    for side in ('margin_left', 'margin_right', 'margin_top', 'margin_bottom'):
        setattr(tf, side, 0)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        _para_dir(p, 'l', rtl=False)
        code_part, _, comment = line.partition('#')
        for tok in re.findall(r'\s+|[A-Za-z_][A-Za-z_0-9]*|\d+(?:\.\d+)?|"[^"]*"|.', code_part):
            run = p.add_run()
            run.text = tok
            color, bold = CODE_TX, False
            if tok in KW:
                color, bold = CODE_KW, True
            elif re.fullmatch(r'\d+(?:\.\d+)?', tok):
                color = CODE_NUM
            elif tok.startswith('"'):
                color = CODE_NUM
            _font(run, size, bold, color, 'Courier New', 'en-US')
        if _ or comment:
            run = p.add_run()
            run.text = '#' + comment
            _font(run, size, False, CODE_CM, 'Courier New', 'en-US')
    return tb


def pic(slide, path, x, y, w=None, h=None):
    return slide.shapes.add_picture(path, P(x), P(y), P(w) if w else None, P(h) if h else None)


NOTES_SRC = {}


def notes(slide, txt):
    ns = slide.notes_slide
    if ns.notes_text_frame is None:
        src = NOTES_SRC.get('slide')
        if src is None:
            raise RuntimeError('set deckkit.NOTES_SRC["slide"] to a slide that has notes')
        tree = ns.shapes._spTree
        for sh in list(ns.shapes):
            tree.remove(sh._element)
        for sh in src.notes_slide.shapes:
            tree.append(copy.deepcopy(sh._element))
    tf = ns.notes_text_frame
    tf.text = txt
    for p in tf.paragraphs:
        _para_dir(p, 'r', True)


def move(prs, slide, index):
    lst = prs.slides._sldIdLst
    ids = list(lst)
    for el in ids:
        if prs.slides.part.related_part(el.get(qn('r:id'))) is slide.part:
            lst.remove(el)
            lst.insert(index, el)
            return
    raise ValueError('slide not found')


def delete(prs, slide):
    lst = prs.slides._sldIdLst
    for el in list(lst):
        rid = el.get(qn('r:id'))
        if prs.slides.part.related_part(rid) is slide.part:
            lst.remove(el)
            prs.part.drop_rel(rid)
            return
    raise ValueError('slide not found')


def remove_shape(shape):
    shape._element.getparent().remove(shape._element)


def bottom_bar(slide, msg_runs, y=452, icon=None):
    """Dashed pill at the bottom, like the field decks' 'robot says' bar."""
    box(slide, 70, y, 820, 40, fill=CARD, line=NAVY, lw=1, dash=True, adj=0.3)
    text(slide, 90, y + 9, 780, 26, [msg_runs], size=14, align='c', anchor='m')


def card(slide, x, y, w, h, head, body, head_color=NAVY, fill=CARD, size=13, head_size=16, line=NAVY):
    box(slide, x, y, w, h, fill=fill, line=line, lw=1.5)
    text(slide, x + 10, y + 10, w - 20, 24, [head], size=head_size, bold=True, color=head_color, align='c')
    text(slide, x + 10, y + 40, w - 20, h - 48, body if isinstance(body, list) else [body],
         size=size, align='c')


# ---------------------------------------------------------------- bidi / language fixing
HEB = re.compile(r'[\u0590-\u05FF]')
LAT = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 _\-\.,=/:%+×÷Ω≈]*[A-Za-z0-9%Ω])?")


def _segments(t):
    """Split text into (chunk, is_latin). Latin chunks: runs of Latin letters/digits (+inner punctuation)."""
    out, pos = [], 0
    for m in LAT.finditer(t):
        if not re.search(r'[A-Za-z]', m.group(0)):
            continue
        if m.start() > pos:
            out.append((t[pos:m.start()], False))
        out.append((m.group(0), True))
        pos = m.end()
    if pos < len(t):
        out.append((t[pos:], False))
    return out


def _set_lang(r_el, lang):
    rPr = r_el.find(qn('a:rPr'))
    if rPr is None:
        rPr = r_el.makeelement(qn('a:rPr'), {})
        r_el.insert(0, rPr)
    rPr.set("lang", lang)


def fix_run_langs(p_el):
    """For one <a:p>: Hebrew-bearing runs are split by script; Hebrew → he-IL, Latin → en-US."""
    for r in list(p_el.findall(qn('a:r'))):
        t_el = r.find(qn('a:t'))
        t = t_el.text or ''
        rPr = r.find(qn('a:rPr'))
        face = None
        if rPr is not None:
            lat = rPr.find(qn('a:latin'))
            face = lat.get('typeface') if lat is not None else None
        if face == 'Courier New':
            continue
        if not HEB.search(t):
            if re.search(r'[A-Za-z]', t):
                _set_lang(r, 'en-US')
            elif re.search(r'[0-9]', t):
                _set_lang(r, 'he-IL')
            continue
        segs = _segments(t)
        if len(segs) == 1:
            _set_lang(r, 'he-IL')
            continue
        parent = r.getparent()
        idx = list(parent).index(r)
        for i, (chunk, is_lat) in enumerate(segs):
            nr = copy.deepcopy(r)
            nr.find(qn('a:t')).text = chunk
            _set_lang(nr, 'en-US' if is_lat else 'he-IL')
            parent.insert(idx + 1 + i, nr)
        parent.remove(r)


def _all_text_shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from _all_text_shapes(sh.shapes)
        elif getattr(sh, 'has_table', False) and sh.has_table:
            for row in sh.table.rows:
                for c in row.cells:
                    yield c
        elif sh.has_text_frame:
            yield sh


def fix_langs(prs):
    n = 0
    for s in prs.slides:
        shapes = list(_all_text_shapes(s.shapes))
        if s.has_notes_slide:
            shapes += list(_all_text_shapes(s.notes_slide.shapes))
        for sh in shapes:
            for p in sh.text_frame.paragraphs:
                fix_run_langs(p._p)
                if HEB.search(''.join(r.text for r in p.runs)):
                    pPr = p._p.get_or_add_pPr()
                    if pPr.get('rtl') != '1':
                        pPr.set('rtl', '1')
                        n += 1000
                n += 1
    return n


def replace_text(slide, old, new):
    """Paragraph-level replace that works even when `old` spans several runs.
    The new text inherits the formatting of the run where `old` starts."""
    n = 0
    for sh in _all_text_shapes(slide.shapes):
        for p in sh.text_frame.paragraphs:
            runs = p.runs
            full = ''.join(r.text for r in runs)
            i = full.find(old)
            if i < 0:
                continue
            j = i + len(old)
            pos = 0
            started = False
            for r in runs:
                a, b = pos, pos + len(r.text)
                pos = b
                if b <= i or a >= j:
                    continue
                t = r.text
                if not started:
                    r.text = t[:i - a] + new + (t[j - a:] if j <= b else '')
                    started = True
                else:
                    r.text = t[j - a:] if j < b else ''
            n += 1
    return n
