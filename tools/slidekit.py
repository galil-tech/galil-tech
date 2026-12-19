# -*- coding: utf-8 -*-
"""slidekit – builds 10-slide Hebrew (RTL, nikud) lesson decks for גדלים למחר from a deck spec.

Usage:  python tools/slidekit.py presentations/src/lesson-03-el.py   -> presentations/drafts/lesson-03-el.pptx
A deck spec is a .py file that defines DECK = {...}  (see presentations/src/README.md and the skill).
"""
import copy, importlib.util, json, os, re, sys
from PIL import Image
from pptx import Presentation
from pptx.util import Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nikud import nikud_some  # noqa: E402

# words that get nikud in the current deck (DECK['nikud_words']): only new and foreign words, never the whole slide
NIKUD_WORDS = set()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG_DIR = os.path.join(ROOT, 'presentations', 'assets', 'img')
CREDITS = json.load(open(os.path.join(IMG_DIR, 'credits.json'), encoding='utf-8')) \
    if os.path.exists(os.path.join(IMG_DIR, 'credits.json')) else {}

W, H = 960, 540  # points (16:9)
FONT = 'Arial'
CODE_FONT = 'Consolas'


def rgb(h):
    return RGBColor.from_string(h)


THEMES = {
    # elementary: brighter, warmer, bigger type
    'el': dict(bg='FFF9EC', ink='1F3A5F', accent='2E8B57', accent2='F2A93B', soft='DCEFD8', dark='16324F',
               title=44, body=34, small=24, tag='יסודי'),
    # middle school: calmer, more "grown-up"
    'mid': dict(bg='F6F8FB', ink='1F3A5F', accent='2E6DB4', accent2='3B7D4F', soft='E3ECF7', dark='14263D',
                title=40, body=28, small=22, tag='חטיבה'),
}
WHITE = 'FFFFFF'

HEB = re.compile(r'[א-ת]')
LATIN = re.compile(r'[A-Za-z]')


# ---------------------------------------------------------------- text
def _runs_for(text):
    """Split a line into (chunk, is_latin) so Hebrew runs get he-IL and Latin words get en-US."""
    if not HEB.search(text):
        return [(text, bool(LATIN.search(text)))]
    tok = r'[0-9]*[A-Za-z][A-Za-z0-9_]*(?:[.\-/+][A-Za-z0-9_]+)*(?:\(\))?'
    parts = re.split(r'(' + tok + r'(?:[ ]' + tok + r')*)', text)
    return [(p, bool(LATIN.match(p))) for p in parts if p]


def _style(run, size, color, bold, latin, face=FONT):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.color.rgb = rgb(color)
    f.name = face
    rPr = run._r.get_or_add_rPr()
    rPr.set('lang', 'en-US' if latin else 'he-IL')
    if not latin:
        rPr.set('altLang', 'en-US')
    for tag in ('a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', face)


def text(slide, x, y, w, h, lines, size, color, bold=False, align='r', anchor='t', nik=True,
         spacing=1.0, gap=6, name=None, face=FONT, rtl=True):
    """lines: list of str or (str, {size, color, bold}) tuples. Returns the textbox shape."""
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Pt(4)
    tf.margin_top = tf.margin_bottom = Pt(2)
    tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
    if isinstance(lines, str):
        lines = [lines]
    for i, ln in enumerate(lines):
        opt = {}
        if isinstance(ln, tuple):
            ln, opt = ln
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pPr.set('algn', {'r': 'r', 'l': 'l', 'c': 'ctr'}[opt.get('align', align)])
        pPr.set('rtl', '1' if (rtl and HEB.search(ln)) else '0')
        p.line_spacing = spacing
        if i:
            p.space_before = Pt(opt.get('gap', gap))
        s = nikud_some(ln, NIKUD_WORDS) if (nik and opt.get('nik', True)) else ln
        for chunk, latin in _runs_for(s):
            r = p.add_run()
            r.text = chunk
            _style(r, opt.get('size', size), opt.get('color', color), opt.get('bold', bold), latin,
                   CODE_FONT if face == CODE_FONT else face)
    return tb


# ---------------------------------------------------------------- shapes
def rect(slide, x, y, w, h, fill, line=None, radius=None, alpha=None, name=None, shadow=False):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(kind, Pt(x), Pt(y), Pt(w), Pt(h))
    if radius:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            sf = s.fill._xPr.find(qn('a:solidFill'))
            clr = sf[0]
            a = clr.makeelement(qn('a:alpha'), {'val': str(int(alpha * 100000))})
            clr.append(a)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1.5)
    else:
        s.line.fill.background()
    if not shadow:
        _no_shadow(s)
    if name:
        s.name = name
    return s


def _no_shadow(s):
    spPr = s._element.spPr
    if spPr.find(qn('a:effectLst')) is None:
        spPr.append(spPr.makeelement(qn('a:effectLst'), {}))


def gradient_rect(slide, x, y, w, h, color, a_from, a_to, angle=0):
    """Rectangle with a one-color alpha gradient (for photo overlays). angle 0 = left→right."""
    s = rect(slide, x, y, w, h, color)
    spPr = s._element.spPr
    sf = spPr.find(qn('a:solidFill'))
    spPr.remove(sf)
    g = etree.SubElement(spPr, qn('a:gradFill'), rotWithShape='1')
    gs = etree.SubElement(g, qn('a:gsLst'))
    for pos, a in ((0, a_from), (100000, a_to)):
        st = etree.SubElement(gs, qn('a:gs'), pos=str(pos))
        c = etree.SubElement(st, qn('a:srgbClr'), val=color)
        etree.SubElement(c, qn('a:alpha'), val=str(int(a * 100000)))
    etree.SubElement(g, qn('a:lin'), ang=str(angle * 60000), scaled='0')
    # gradFill must come right after the geometry, before a:ln
    ln = spPr.find(qn('a:ln'))
    if ln is not None:
        spPr.remove(g)
        ln.addprevious(g)
    return s


def circle(slide, x, y, d, fill, line=None):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Pt(x), Pt(y), Pt(d), Pt(d))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(3)
    else:
        s.line.fill.background()
    _no_shadow(s)
    return s


def arrow_left(slide, x, y, w, h, color):
    s = slide.shapes.add_shape(MSO_SHAPE.LEFT_ARROW, Pt(x), Pt(y), Pt(w), Pt(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    _no_shadow(s)
    return s


def image(slide, key, x, y, w, h, credit=True, credit_side='l', contain=False):
    """Picture cropped to fill the box, with a small license credit on it.
    contain=True (illustrations): the whole picture, scaled to fit and centred, nothing cropped."""
    # 'sk-l03-cycle|leaf-sun': the first picture that exists. The illustration (from Grok, by the prompts file)
    # wins once it is saved in assets/img; until then the photo after the bar stands in.
    for k in key.split('|'):
        if os.path.exists(os.path.join(IMG_DIR, k + '.jpg')):
            key = k
            break
    path = os.path.join(IMG_DIR, key + '.jpg')
    iw, ih = Image.open(path).size
    box_r, img_r = w / h, iw / ih
    if contain:
        if img_r > box_r:
            nh = w / img_r; y, h = y + (h - nh) / 2, nh
        else:
            nw = h * img_r; x, w = x + (w - nw) / 2, nw
    pic = slide.shapes.add_picture(path, Pt(x), Pt(y), Pt(w), Pt(h))
    if contain:
        pass
    elif img_r > box_r:  # too wide → crop sides
        c = (1 - box_r / img_r) / 2
        pic.crop_left = pic.crop_right = c
    else:
        c = (1 - img_r / box_r)
        top = CREDITS.get(key, {}).get('focus_top', 0.5)
        pic.crop_top, pic.crop_bottom = c * top, c * (1 - top)
    pic.name = 'img:' + key
    if credit and key in CREDITS:
        cr = CREDITS[key]
        label = f"{cr['artist']} · {cr['license']} · {cr.get('source', 'Wikimedia Commons')}"
        tw = min(w - 8, 7 + len(label) * 4.1)
        cx = x + 4 if credit_side == 'l' else x + w - tw - 4
        if contain:  # drawing on paper: grey text under the picture, no dark box
            text(slide, cx, y + h + 1, tw, 12, label, 7, '8A8578', align='l', nik=False, name='credit', rtl=False)
        else:
            rect(slide, cx, y + h - 17, tw, 13, '000000', alpha=0.45, name='credit')
            text(slide, cx, y + h - 18, tw, 14, label, 7, WHITE, align='l', nik=False, name='credit', rtl=False)
    return pic


def notes(slide, s):
    """Speaker notes, RTL like the slides: one paragraph per sentence, rtl=1, right-aligned,
    Hebrew runs he-IL and Latin runs en-US (so brackets and full stops stay on the right side).
    No nikud in the notes: they are for the teacher."""
    if not s:
        return
    tf = slide.notes_slide.notes_text_frame
    tf.text = ''
    sentences = [x for x in re.split(r'(?<=[.?!])\s+(?=[^\s])', s.strip()) if x]
    for i, sent in enumerate(sentences):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pPr.set('rtl', '1')
        pPr.set('algn', 'r')
        for chunk, latin in _runs_for(sent):
            r = p.add_run()
            r.text = chunk
            _style(r, 12, '000000', False, latin)


def background(slide, color):
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(color)


# ---------------------------------------------------------------- animation (appear on click, fade)
def appear_on_click(slide, groups):
    """groups: list of lists of shapes; each inner list appears together on one click."""
    groups = [g for g in groups if g]
    if not groups:
        return
    ids = iter(range(3, 10000))
    P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
    clicks = []
    for g in groups:
        effects = []
        for k, shp in enumerate(g):
            spid = shp.shape_id
            node = 'clickEffect' if k == 0 else 'withEffect'
            effects.append(
                f'<p:par><p:cTn id="{next(ids)}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="{node}">'
                f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                f'<p:set><p:cBhvr><p:cTn id="{next(ids)}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{next(ids)}" dur="400"/>'
                f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
                f'</p:childTnLst></p:cTn></p:par>')
        clicks.append(
            f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            + ''.join(effects) +
            '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
    xml = (f'<p:timing xmlns:p="{P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
           f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
           + ''.join(clicks) +
           '</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
           '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
           '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    slide._element.append(etree.fromstring(xml))


def fade_transition(slide):
    P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
    tr = etree.fromstring(f'<p:transition xmlns:p="{P}" spd="med"><p:fade/></p:transition>')
    timing = slide._element.find(qn('p:timing'))
    if timing is not None:
        timing.addprevious(tr)
    else:
        slide._element.append(tr)


# ---------------------------------------------------------------- common chrome
def tag_pill(slide, T, s, x=None, y=22, dark=False):
    w = 16 + len(s) * 8.6
    x = W - 40 - w if x is None else x
    rect(slide, x, y, w, 28, T['accent2'] if not dark else WHITE, radius=0.5)
    text(slide, x, y + 1, w, 26, s, 14, WHITE if not dark else T['ink'], bold=True, align='c', anchor='m')


def fit(s, size, w, minimum=26):
    n = len(re.sub(r'[\u0591-\u05C7]', '', s))
    return max(minimum, min(size, int(w / (0.56 * max(n, 1)))))


def title_bar(slide, T, s, y=34, color=None, size=None, x=48, w=None):
    w = w or (W - 2 * x)
    return text(slide, x, y, w, 70, s, fit(s, size or T['title'], w - 10), color or T['ink'], bold=True, anchor='m')


def foot_line(slide, T, s, y=470, color=None, size=None):
    rect(slide, 48, y, W - 96, 44, T['soft'], radius=0.3)
    return text(slide, 60, y + 2, W - 120, 40, s, size or T['small'], color or T['ink'], bold=True, align='c', anchor='m')


def page_no(slide, T, n):
    text(slide, 18, H - 28, 40, 20, str(n), 11, '8A96A8', align='l', nik=False, name='pageno')


# ---------------------------------------------------------------- layouts
def L_cover(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    image(s, d['img'], 0, 0, W, H, credit_side='l')
    gradient_rect(s, 0, 0, W, H, T['dark'], 0.05, 0.92, angle=0)
    tag_pill(s, T, d.get('tag') or f"שיעור {deck['lesson']} · {T['tag']}")
    text(s, 300, 170, 620, 150, d['title'], 56, WHITE, bold=True, anchor='b', spacing=0.95)
    rect(s, 760, 330, 160, 6, T['accent2'])
    if d.get('sub'):
        text(s, 300, 345, 620, 110, d['sub'], 28, 'E8EEF5', anchor='t')
    return s


def L_photo(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    image(s, d['img'], 0, 0, 430, H)
    title_bar(s, T, d['title'], y=50, x=470, w=W - 470 - 40)
    rect(s, W - 40 - 90, 122, 90, 6, T['accent'])
    shapes = []
    y = 150
    for ln in d.get('lines', []):
        tb = text(s, 470, y, W - 470 - 40, 70, ln, T['body'], T['ink'], anchor='t')
        shapes.append(tb)
        y += d.get('step', 72)
    if d.get('big'):
        rect(s, 470, 400, W - 470 - 40, 90, T['accent'], radius=0.2)
        tb = text(s, 480, 402, W - 470 - 60, 86, d['big'], T['body'] + 2, WHITE, bold=True, align='c', anchor='m')
        shapes.append(tb)
    if d.get('appear'):
        appear_on_click(s, [[x] for x in shapes[1:]] if d['appear'] == 'each' else [shapes[-1:]])
    return s


def L_question(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    if d.get('img'):
        image(s, d['img'], 0, 0, W, H)
        rect(s, 0, 0, W, H, T['dark'], alpha=0.62)
    else:
        background(s, T['accent'])
    if d.get('kicker'):
        tag_pill(s, T, d['kicker'], x=(W - (16 + len(d['kicker']) * 8.6)) / 2, y=110, dark=True)
    text(s, 80, 150, W - 160, 210, d['q'], d.get('size', 46), WHITE, bold=True, align='c', anchor='m', spacing=1.05)
    if d.get('answer'):
        rect(s, W / 2 - 170, 390, 340, 80, T['accent2'], radius=0.3)
        a = text(s, W / 2 - 170, 392, 340, 76, d['answer'], 40, WHITE, bold=True, align='c', anchor='m')
        appear_on_click(s, [[a, ]])
    elif d.get('sub'):
        text(s, 80, 380, W - 160, 80, d['sub'], T['small'] + 4, 'E8EEF5', align='c', anchor='t')
    return s


def L_bignum(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    items = d['items']
    n = len(items)
    cw = (W - 96 - (n - 1) * 24) / n
    groups = []
    for i, it in enumerate(items):
        x = W - 48 - (i + 1) * cw - i * 24  # RTL: first item on the right
        rect(s, x, 130, cw, 300, WHITE, line=T['soft'], radius=0.08)
        lab = text(s, x + 10, 150, cw - 20, 80, it[0], T['small'] + 2, T['ink'], bold=True, align='c', anchor='m')
        num = text(s, x + 10, 235, cw - 20, 110, it[1], d.get('numsize', 60), T['accent'], bold=True, align='c',
                   anchor='m', nik=True)
        if len(it) > 2:
            sub = text(s, x + 10, 350, cw - 20, 70, it[2], T['small'], '5B6B7F', align='c', anchor='t')
            groups.append([num, sub])
        else:
            groups.append([num])
    if d.get('foot'):
        f = foot_line(s, T, d['foot'])
    if d.get('appear', True):
        appear_on_click(s, groups)
    return s


def L_stairs(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    items = d['items']
    n = len(items)
    sw = (W - 96) / n
    groups = []
    colors = ['CFE8C9', 'A9D7A0', '7FC27A', '4FA25A', '2E8B57']
    for i, (name, num) in enumerate(items):
        x = W - 48 - (i + 1) * sw  # RTL: smallest on the right
        hgt = 60 + i * 55
        y = 470 - hgt
        rect(s, x + 4, y, sw - 8, hgt, colors[i % 5], radius=0.06)
        text(s, x + 4, y + 6, sw - 8, 40, name, T['small'] + 2, T['dark'] if i < 3 else WHITE, bold=True, align='c')
        nb = text(s, x - 6, y - 64, sw + 12, 58, num, 26, T['ink'], bold=True, align='c', anchor='b')
        groups.append([nb])
    if d.get('foot'):
        text(s, 48, 478, W - 96, 40, d['foot'], T['small'], T['ink'], align='c', anchor='m')
    appear_on_click(s, groups)
    return s


def L_cards(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    items = d['items']
    n = len(items)
    gap = 20
    cw = (W - 96 - (n - 1) * gap) / n
    has_text = any(it.get('text') for it in items)
    ch = (300 if has_text else 230) if not any(it.get('img') for it in items) else 330
    bottom = 455 if d.get('foot') else 510
    top = 115 + max(0, (bottom - 115 - ch) / 2)
    groups = []
    for i, it in enumerate(items):
        x = W - 48 - (i + 1) * cw - i * gap
        g = []
        g.append(rect(s, x, top, cw, ch, WHITE, line=T['soft'], radius=0.06))
        if it.get('img'):
            g.append(image(s, it['img'], x, top, cw, ch * 0.5, credit=True))
            ty = top + ch * 0.5 + 10
        else:
            g.append(circle(s, x + cw / 2 - 50, top + 22, 100, T['soft']))
            g.append(text(s, x + cw / 2 - 50, top + 24, 100, 96, it.get('icon', ''), 48, T['ink'], align='c', anchor='m', nik=False, name='icon'))
            ty = top + 134
        g.append(text(s, x + 8, ty, cw - 16, 50, it['head'], T['body'], it.get('color', T['accent']), bold=True, align='c', anchor='m'))
        if it.get('text'):
            g.append(text(s, x + 8, ty + 54, cw - 16, top + ch - ty - 58, it['text'], T['small'] + 2, T['ink'], align='c', anchor='t'))
        groups.append(g)
    if d.get('foot'):
        foot_line(s, T, d['foot'])
    if d.get('appear'):
        appear_on_click(s, groups)
    return s


def L_flow(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    steps = d['steps']
    n = len(steps)
    aw = 34
    cw = (W - 96 - (n - 1) * aw) / n
    groups = []
    for i, st in enumerate(steps):
        x = W - 48 - (i + 1) * cw - i * aw
        g = []
        d0 = min(cw - 20, 120)
        g.append(circle(s, x + cw / 2 - d0 / 2, 135, d0, st.get('fill', T['soft']), line=T['accent'] if st.get('hl') else None))
        g.append(text(s, x + cw / 2 - d0 / 2, 137, d0, d0, st.get('icon', str(i + 1)), 44 if st.get('icon') else 46,
                      T['ink'], bold=not st.get('icon'), align='c', anchor='m', nik=False, name='icon'))
        g.append(text(s, x, 135 + d0 + 10, cw, 50, st['head'], T['body'], T['accent'], bold=True, align='c', anchor='t'))
        if st.get('text'):
            g.append(text(s, x, 135 + d0 + 58, cw, 120, st['text'], T['small'], T['ink'], align='c', anchor='t'))
        if i < n - 1:
            g.append(arrow_left(s, x - aw + 2, 135 + d0 / 2 - 12, aw - 4, 24, T['accent2']))
        groups.append(g)
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups[1:] if d['appear'] == 'after_first' else groups)
    return s


def L_versus(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    cols = [d['right'], d['left']]  # RTL: "right" is read first
    cw = (W - 96 - 30) / 2
    groups = []
    for i, c in enumerate(cols):
        x = W - 48 - cw if i == 0 else 48
        bh = 330 if d.get('foot') else 370
        g = [rect(s, x, 115, cw, bh, WHITE, line=c.get('color', T['accent']), radius=0.06)]
        rect(s, x, 115, cw, 64, c.get('color', T['accent']), radius=0.2)
        y = 115
        if c.get('img'):
            g.append(image(s, c['img'], x + 10, 190, cw - 20, 140))
        g.append(text(s, x + 14, y + 6, cw - 28, 52, c['head'], T['body'] + 2, WHITE, bold=True, align='c', anchor='m'))
        g.append(text(s, x + 14, y + 74, cw - 28, bh - 84, c['lines'], T['body'] - 2, T['ink'], align='c', anchor='m', gap=14))
        groups.append(g)
    if d.get('vs', True):
        vt = d.get('vs_text', 'מול')
        dd = max(56, 14 + len(vt) * 11)
        circle(s, W / 2 - dd / 2, 300 - dd / 2, dd, T['accent2'])
        text(s, W / 2 - dd / 2, 300 - dd / 2, dd, dd, vt, 18, WHITE, bold=True, align='c', anchor='m', nik=False, name='icon')
    if d.get('foot'):
        foot_line(s, T, d['foot'])
    if d.get('appear'):
        appear_on_click(s, groups[1:])
    return s


def L_steps(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    has_img = bool(d.get('img'))
    xr = W - 48
    tw = (W - 96 - 330) if has_img else (W - 96)
    if has_img:
        image(s, d['img'], 48, 120, 300, 350)
    title_bar(s, T, d['title'])
    items = d['items']
    rowh = min(78, 350 / len(items))
    groups = []
    for i, it in enumerate(items):
        y = 125 + i * rowh
        c = circle(s, xr - 50, y + (rowh - 50) / 2, 50, T['accent'])
        n = text(s, xr - 50, y + (rowh - 50) / 2, 50, 50, str(i + 1), 22, WHITE, bold=True, align='c', anchor='m', nik=False, name='icon')
        t = text(s, xr - tw, y, tw - 66, rowh, it, T['body'] - 2, T['ink'], anchor='m')
        groups.append([c, n, t])
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups)
    return s


def L_code(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    cx, cw = 48, 520
    lines = d['code'].strip('\n').split('\n')
    ch = min(370, 28 * len(lines) + 34)
    rect(s, cx, 125, cw, ch, '1E2A38', radius=0.04, name='code')
    text(s, cx + 16, 140, cw - 32, ch - 26, [(l, {'gap': 0}) for l in lines], 20, 'F3F0E7', align='l', nik=False,
         name='code', face=CODE_FONT, rtl=False, spacing=1.1)
    y = 130
    for ln in d.get('lines', []):
        text(s, cx + cw + 24, y, W - cx - cw - 24 - 48, 90, ln, T['small'] + 2, T['ink'], anchor='t')
        y += d.get('step', 92)
    if d.get('foot'):
        foot_line(s, T, d['foot'])
    return s


def _wire(slide, x1, y1, x2, y2, color, width=4):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    c.name = 'wire'
    return c


WIRE_COLORS = {'power': 'C0392B', 'power5': 'E67E22', 'gnd': '2B2B2B', 'signal': '2E6DB4', 'data': '7D3C98'}


def L_wiring(prs, T, d, deck):
    """A wiring schematic (סכמת חיבורים, בן 19.12): the controller on the right (Hebrew reads from the right),
    the parts on the left, one row per wire. Each wire is coloured by its job and labelled with that job,
    so the slide teaches the principle (power, ground, signal) and not a specific kit.
    d['board']: the controller's label · d['parts']: [{name, sub, wires: [(board_pin, part_pin, kind, label)]}]
    kind: power / power5 / gnd / signal / data."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    rows = sum(len(pt['wires']) for pt in d['parts'])
    gaps = len(d['parts']) - 1
    top, bottom = 120, (448 if d.get('foot') else 505)
    rh = min(46, (bottom - top - gaps * 18) / max(rows, 1))
    bx, bw = W - 48 - 190, 190          # controller block
    px, pw = 48, 210                    # part blocks
    y = top + (bottom - top - rows * rh - gaps * 18) / 2
    btop = y
    bh = rows * rh + gaps * 18
    rect(s, bx, btop, bw, bh, '1E2A38', radius=0.06, name='board')  # drawn first, so the pin labels sit on it
    text(s, bx + 80, btop, bw - 86, bh, [d.get('board', 'בקר'), (d.get('board_sub', ''), {'size': T['small'] - 6, 'bold': False})],
         T['small'], WHITE, bold=True, anchor='m', align='c')
    groups = []
    for pt in d['parts']:
        g = []
        h = rh * len(pt['wires'])
        g.append(rect(s, px, y, pw, h, WHITE, line='C9D3DF', radius=0.08, name='part'))
        g.append(text(s, px + 8, y + 2, pw - 88, h - 4, [pt['name']] + ([(pt['sub'], {'size': T['small'] - 6, 'bold': False})] if pt.get('sub') else []),
                      T['small'] - 2, T['accent'], bold=True, anchor='m', align='c'))
        for i, (bp, pp, kind, label) in enumerate(pt['wires']):
            wy = y + rh * i + rh / 2
            col = WIRE_COLORS.get(kind, kind)
            g.append(text(s, px + pw - 66, wy - 13, 62, 26, pp, T['small'] - 6, T['ink'], bold=True, align='l', anchor='m', nik=False, name='pin'))
            g.append(_wire(s, px + pw, wy, bx, wy, col))
            g.append(text(s, px + pw + 10, wy - 26, bx - px - pw - 20, 24, label, T['small'] - 6, col, bold=True, align='c', anchor='b'))
            g.append(text(s, bx + 6, wy - 13, 80, 26, bp, T['small'] - 6, WHITE, bold=True, align='l', anchor='m', nik=False, name='pin'))
        groups.append(g)
        y += h + 18
    # pin labels sit on the dark board: repaint them white
    for shp in s.shapes:
        if shp.has_text_frame and shp.left >= Pt(bx) and shp.left < Pt(bx + 80):
            for p in shp.text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = rgb('FFFFFF')
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups[1:] if len(groups) > 1 else groups)
    return s


def L_pseudo(prs, T, d, deck):
    """Code taught in Hebrew (בן 19.12): Hebrew pseudo-code on the right, and in middle school the working
    MicroPython on the left, row for row. Leading spaces = indentation (2 spaces per level).
    d['pseudo']: [str] · d['code']: [str] (optional, same number of rows)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    ps = d['pseudo']
    code = d.get('code')
    n = max(len(ps), len(code or []))
    top = 122
    bottom = 448 if d.get('foot') else 505
    rh = min(40, (bottom - top - 24) / n)
    size = T['small'] if code else T['body'] - 4
    if code:
        rw = 430
        rx = W - 48 - rw
        cx, cw = 48, W - 96 - rw - 20
    else:
        rw, rx = W - 160, 80
    h = rh * n + 24
    rect(s, rx, top, rw, h, 'FFF8E7', line='E8D9B0', radius=0.04, name='pseudo')
    text(s, rx, top - 24, rw, 22, 'בעברית', T['small'] - 6, T['accent2'], bold=True, align='r', name='icon')
    if code:
        rect(s, cx, top, cw, h, '1E2A38', radius=0.04, name='code')
        text(s, cx, top - 24, cw, 22, 'MicroPython · ESP32-S3', T['small'] - 6, T['accent2'], bold=True, align='l', nik=False, name='icon')
    for i in range(n):
        y = top + 12 + i * rh
        if i < len(ps):
            ln = ps[i]
            ind = (len(ln) - len(ln.lstrip(' '))) // 2
            text(s, rx + 12, y, rw - 24 - ind * 30, rh, ln.strip(), size, T['ink'], bold=False, align='r', anchor='m')
        if code and i < len(code):
            text(s, cx + 12, y, cw - 24, rh, code[i], size - 4, 'F3F0E7', align='l', anchor='m', nik=False,
                 face=CODE_FONT, rtl=False, name='code')
    if d.get('foot'):
        foot_line(s, T, d['foot'])
    return s


def L_illus(prs, T, d, deck):
    """An illustration that carries the idea (בן, 19.12: "ציורים וחיה"), like a textbook page:
    title across the top, the drawing on the left (whole, not cropped), a few short lines on the right,
    and optionally one highlighted sentence. d: title, img, lines=[...], big, foot, appear."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    wide = d.get('wide', 0.5)
    iw = (W - 96 - 30) * wide
    bottom = 450 if d.get('foot') else 492
    pic = image(s, d['img'], 48, 112, iw, bottom - 112 - 14, contain=True)
    tx = 48 + iw + 30
    tw = W - 48 - tx
    shapes = []
    y = 122
    for ln in d.get('lines', []):
        if isinstance(ln, tuple):
            head, body = ln
            tb = text(s, tx, y, tw, 100, [head, (body, {'bold': False, 'size': T['small']})], T['small'] + 2, T['accent'], bold=True, gap=2)
            y += d.get('step', 92)
        else:
            tb = text(s, tx, y, tw, 70, ln, T['body'] - 2, T['ink'])
            y += d.get('step', 66)
        shapes.append(tb)
    if d.get('big'):
        by = bottom - 78
        r = rect(s, tx, by, tw, 72, T.get('soft', 'E9E4D6'), line=T['accent'], radius=0.08)
        tb = text(s, tx + 10, by, tw - 20, 72, d['big'], T['small'] + 2, T['ink'], bold=True, align='r', anchor='m')
        shapes.append([r, tb])
    if d.get('foot'):
        shapes.append(foot_line(s, T, d['foot']))
    if d.get('appear'):
        appear_on_click(s, [x if isinstance(x, list) else [x] for x in shapes[1:]])
    return s


def L_illus_cover(prs, T, d, deck):
    """Cover on paper: tag, big title and one question on top, a wide drawing across the bottom."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    text(s, 48, 40, W - 96, 24, d.get('tag', ''), T['small'] - 6, T['accent'], bold=True)
    text(s, 48, 66, W - 96, 70, d['title'], T['title'] + 8, T['dark'], bold=True)
    text(s, 48, 140, W - 96, 70, d.get('sub', ''), T['small'], T['ink'])
    image(s, d['img'], 60, 222, W - 120, 290, contain=True)
    return s


def L_close(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    if T.get('sketch'):
        # paper page: an illustration on the left, three plain notebook lines on the right (no dark bubbles)
        background(s, T['bg'])
        title_bar(s, T, d.get('title', 'לפני שנפרדים'))
        tx = 48
        if d.get('img'):
            image(s, d['img'], 48, 120, 300, 340, contain=True)
            tx = 48 + 300 + 30
        y = 128
        for b in d['blocks']:
            text(s, tx, y, W - 48 - tx, 30, b['head'], T['small'], T['accent2'], bold=True)
            text(s, tx, y + 32, W - 48 - tx, 70, b['text'], T['body'] - 2, T['ink'], bold=True)
            ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(tx), Pt(y + 112), Pt(W - 48), Pt(y + 112))
            ln.line.color.rgb = rgb('C9C1AC'); ln.line.width = Pt(1)
            y += 120
        return s
    background(s, T['dark'])
    if d.get('img'):
        image(s, d['img'], 0, 0, W, H)
        rect(s, 0, 0, W, H, T['dark'], alpha=0.78)
    title_bar(s, T, d.get('title', 'לפני שנפרדים'), color=WHITE)
    y = 130
    blocks = d['blocks']
    bh = (360 - (len(blocks) - 1) * 18) / len(blocks)
    for b in blocks:
        rect(s, 80, y, W - 160, bh, WHITE, alpha=0.12, radius=0.12)
        rect(s, W - 80 - 8, y + 14, 8, bh - 28, b.get('color', 'A8E6A1'))
        text(s, 100, y + 8, W - 210, 34, b['head'], T['small'], b.get('color', 'A8E6A1'), bold=True, anchor='t')
        text(s, 100, y + 40, W - 210, bh - 46, b['text'], T['body'], WHITE, bold=True, anchor='t')
        y += bh + 18
    return s


def L_cycle(prs, T, d, deck):
    """A cycle drawn as a ring (מעגל החנקן, חוג סגור, לולאה). Starts at the top and turns counterclockwise,
    so the first step after the top is on the left, like reading Hebrew."""
    import math
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    steps = d['steps']
    n = len(steps)
    foot = d.get('foot')
    cx, cy = W / 2, (290 if foot else 310)
    rx, ry = 285, (112 if foot else 140)
    ring = s.shapes.add_shape(MSO_SHAPE.OVAL, Pt(cx - rx), Pt(cy - ry), Pt(2 * rx), Pt(2 * ry))
    ring.fill.background()
    ring.line.color.rgb = rgb(T['accent2'])
    ring.line.width = Pt(5)
    _no_shadow(ring)
    if d.get('center'):
        text(s, cx - 150, cy - 40, 300, 80, d['center'], T['body'], T['accent'], bold=True, align='c', anchor='m')
    groups = []
    cw, chh = 190, (92 if foot else 100)
    for i, st in enumerate(steps):
        th = math.radians(90 + i * 360 / n)
        x, y = cx + rx * math.cos(th), cy - ry * math.sin(th)
        g = []
        # arrowhead on the ring, halfway to the next step, pointing the way the cycle turns
        tm = math.radians(90 + (i + 0.5) * 360 / n)
        ax, ay = cx + rx * math.cos(tm), cy - ry * math.sin(tm)
        dx, dy = -rx * math.sin(tm), -ry * math.cos(tm)
        tri = s.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Pt(ax - 15), Pt(ay - 15), Pt(30), Pt(30))
        tri.fill.solid()
        tri.fill.fore_color.rgb = rgb(T['accent2'])
        tri.line.fill.background()
        tri.rotation = math.degrees(math.atan2(dx, -dy))
        _no_shadow(tri)
        g.append(rect(s, x - cw / 2, y - chh / 2, cw, chh, WHITE, line=T['accent'] if st.get('hl') else T['soft'],
                      radius=0.18))
        g.append(text(s, x + cw / 2 - 62, y - chh / 2 + 6, 56, chh - 12, st.get('icon', str(i + 1)), 34, T['ink'],
                      align='c', anchor='m', nik=False, name='icon'))
        lines = [(st['head'], {'size': T['body'] - 2, 'bold': True, 'color': T['accent']})]
        if st.get('text'):
            lines.append((st['text'], {'size': T['small'] - 2, 'gap': 0}))
        g.append(text(s, x - cw / 2 + 6, y - chh / 2 + 4, cw - 70, chh - 8, lines, T['small'], T['ink'], anchor='m'))
        groups.append(g + [tri])
    if foot:
        foot_line(s, T, foot)
    if d.get('appear'):
        # the first step is there from the start; each click adds the arrow into a step and the step
        rest = [[groups[i - 1][-1]] + groups[i][:-1] for i in range(1, n)] + [[groups[-1][-1]]]
        appear_on_click(s, rest)
    return s


def L_formula(prs, T, d, deck):
    """A formula as an addition (פוטוסינתזה): term + term + term, then a sign, then the result.
    Not a process: no arrows between the terms. Reads right to left."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    terms, result = d['terms'], d['result']
    sign = d.get('sign', 'arrow')
    plus = d.get('op', '+')  # the sign between terms: '+' (default) or '×' (חוק אוהם)
    n = len(terms) + len(result)
    opw, sgw = 46, 120
    cw = (W - 96 - (n - 2) * opw - sgw) / n
    x = W - 48
    top = 175
    groups, cur = [], []

    def term(t, x):
        g = []
        dd = min(cw - 10, 116)
        g.append(circle(s, x - cw / 2 - dd / 2, top, dd, t.get('fill', T['soft'])))
        g.append(text(s, x - cw / 2 - dd / 2, top + 2, dd, dd, t.get('icon', ''), 46, T['ink'], align='c', anchor='m',
                      nik=False, name='icon'))
        g.append(text(s, x - cw - 10, top + dd + 8, cw + 20, 50, t['head'], T['body'], T['accent'], bold=True,
                      align='c', anchor='t'))
        if t.get('text'):
            g.append(text(s, x - cw - 10, top + dd + 56, cw + 20, 70, t['text'], T['small'], T['ink'], align='c'))
        return g

    def op(sym, x, w):
        return text(s, x - w, top + 20, w, 76, sym, 54, T['accent2'], bold=True, align='c', anchor='m', nik=False,
                    name='icon')

    for i, t in enumerate(terms):
        cur += term(t, x)
        x -= cw
        if i < len(terms) - 1:
            cur.append(op(plus, x, opw))
            x -= opw
    groups.append(cur)
    cur = []
    if sign == '=':
        cur.append(op('=', x, sgw))
    else:  # chemistry arrow, pointing left (the way Hebrew reads)
        cur.append(arrow_left(s, x - sgw + 12, top + 40, sgw - 24, 36, T['accent2']))
        if d.get('over'):
            cur.append(text(s, x - sgw - 10, top - 4, sgw + 20, 40, d['over'], T['small'], T['ink'], bold=True,
                            align='c', anchor='b'))
    x -= sgw
    for i, t in enumerate(result):
        cur += term(t, x)
        x -= cw
        if i < len(result) - 1:
            cur.append(op(plus, x, opw))
            x -= opw
    groups.append(cur)
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups[1:])
    return s


def L_chart(prs, T, d, deck):
    """A real (editable) PowerPoint chart, always the math way round, even in a Hebrew deck:
    y axis on the left, x values growing from left to right, Hebrew axis titles left of y and under x."""
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    cd = CategoryChartData()
    cd.categories = [nikud_some(c, NIKUD_WORDS) for c in d['x']]
    for name, vals in d['series']:
        cd.add_series(name, vals)
    kind = {'line': XL_CHART_TYPE.LINE_MARKERS, 'bar': XL_CHART_TYPE.COLUMN_CLUSTERED}[d.get('kind', 'line')]
    bottom = 455 if d.get('foot') else 515
    gf = s.shapes.add_chart(kind, Pt(70), Pt(112), Pt(W - 140), Pt(bottom - 112), cd)
    gf.name = 'chart'
    ch = gf.chart
    ch.font.size = Pt(T['small'] - 4)
    ch.font.name = FONT
    ch.has_title = False  # the slide title is the chart title
    ch.has_legend = False  # a Hebrew legend jumbles in PowerPoint; each line is named at its end instead
    cat, val = ch.category_axis, ch.value_axis
    cat.reverse_order = False                  # x grows left to right
    cat.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    cat.tick_labels.font.size = Pt(T['small'])
    cat.tick_labels.font.bold = True
    val.major_gridlines.format.line.color.rgb = rgb('D9DEE6')
    if d.get('ymax') is not None:
        val.maximum_scale = d['ymax']
    val.minimum_scale = d.get('ymin', 0)
    for ax, title in ((cat, d['x_title']), (val, d['y_title'])):
        ax.has_title = True
        tf = ax.axis_title.text_frame
        tf.text = title
        for p in tf.paragraphs:
            p._p.get_or_add_pPr().set('rtl', '1')
            for chunk_run in p.runs:
                _style(chunk_run, T['small'] - 2, T['ink'], True, False)
    # y axis on the left edge, crossing x at its start (also when Office runs in a right-to-left language)
    valAx = ch._chartSpace.find('.//' + qn('c:valAx'))
    valAx.find(qn('c:axPos')).set('val', 'l')
    catAx = ch._chartSpace.find('.//' + qn('c:catAx'))
    catAx.find(qn('c:axPos')).set('val', 'b')
    plot = ch.plots[0]
    for k, ser in enumerate(plot.series):
        col = [T['accent'], T['accent2'], 'C0504D'][k % 3]
        if kind == XL_CHART_TYPE.LINE_MARKERS and d.get('colors'):  # one colour per line
            col = d['colors'][k % len(d['colors'])]
        if kind == XL_CHART_TYPE.LINE_MARKERS:
            ser.format.line.color.rgb = rgb(col)
            ser.format.line.width = Pt(3.5)
            ser.smooth = False
            ser.marker.format.fill.solid()
            ser.marker.format.fill.fore_color.rgb = rgb(col)
            ser.marker.format.line.color.rgb = rgb(col)
            if k in d.get('dash', []):  # a forecast / projection: dashed line
                from pptx.enum.dml import MSO_LINE_DASH_STYLE
                ser.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            if len(plot.series) > 1:  # name the line next to its last real point (None = no data)
                from pptx.enum.chart import XL_LABEL_POSITION
                vals = d['series'][k][1]
                last = max(j for j, v in enumerate(vals) if v is not None)
                dl = ser.points[last].data_label
                dl.position = XL_LABEL_POSITION.ABOVE
                dl.has_text_frame = True
                dl.text_frame.text = d['series'][k][0]
                for p in dl.text_frame.paragraphs:
                    p._p.get_or_add_pPr().set('rtl', '1')
                    for r in p.runs:
                        _style(r, T['small'] - 4, col, True, False)
        else:
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = rgb(col)
            plot.gap_width = 70
            if len(plot.series) == 1 and d.get('colors'):  # one color per bar (e.g. flood vs drip)
                for j, c in enumerate(d['colors']):
                    pt = ser.points[j]
                    pt.format.fill.solid()
                    pt.format.fill.fore_color.rgb = rgb(c)
        if d.get('labels', kind != XL_CHART_TYPE.LINE_MARKERS):  # the number on top of each bar
            plot.has_data_labels = True
            dls = plot.data_labels
            dls.font.size = Pt(T['small'])
            dls.font.bold = True
            dls.font.color.rgb = rgb(T['ink'])
            if d.get('unit_fmt'):
                dls.number_format = d['unit_fmt']
                dls.number_format_is_linked = False
    if d.get('foot'):
        f = foot_line(s, T, d['foot'])
        if d.get('appear'):  # guess first, then the punchline
            appear_on_click(s, [[f]])
    return s


def L_comic(prs, T, d, deck):
    """A story in panels (a state that changes), not a chart. Panels read right to left.
    d: title, panels=[dict(img=, cap=)...] (2 or 3), foot, appear (panels after the first appear on click)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    P = d['panels']
    n = len(P)
    gap = 24
    pw = (W - 96 - gap * (n - 1)) / n
    ph = min(pw * 620 / 800, 300)  # leave room for captions above the foot line
    pw = ph * 800 / 620
    x0 = (W - (n * pw + gap * (n - 1))) / 2
    y = 104
    groups = []
    for i, p in enumerate(P):
        x = W - x0 - pw - i * (pw + gap)  # first panel on the right
        pic = image(s, p['img'], x, y, pw, ph, contain=d.get('contain', False))
        cap = text(s, x, y + ph + 14, pw, 44, p['cap'], T['small'] if T.get('sketch') else T['body'], T['ink'], bold=True, align='c', anchor='t')
        groups.append([pic, cap])
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups[1:])
    return s


def _glow(tb, color):
    """Soft paper-coloured halo around the letters, so text reads on a busy picture without a box."""
    from pptx.oxml.ns import qn
    from lxml import etree
    for p in tb.text_frame.paragraphs:
        for r in p.runs:
            rPr = r._r.get_or_add_rPr()
            for old in rPr.findall(qn('a:effectLst')):
                rPr.remove(old)
            eff = etree.SubElement(rPr, qn('a:effectLst'))
            g = etree.SubElement(eff, qn('a:glow'), rad='76200')
            c = etree.SubElement(g, qn('a:srgbClr'), val=color)
            etree.SubElement(c, qn('a:alpha'), val='85000')
            # effectLst must come before latin/ea/cs font elements in rPr
            for tag in ('a:latin', 'a:ea', 'a:cs', 'a:sym'):
                el = rPr.find(qn(tag))
                if el is not None:
                    rPr.remove(eff); el.addprevious(eff); break


def L_canvas(prs, T, d, deck):
    """Full-bleed original illustration, Hebrew text placed straight on it (no boxes, no emoji).
    d: img, texts=[dict(t=, x=, y=, w=, h=, size=, color=hex, bold=, align='r'|'c'|'l', step=0)], step>0 appears on click."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    image(s, d['img'], 0, 0, W, H)
    steps = {}
    for t in d['texts']:
        tb = text(s, t['x'], t['y'], t['w'], t.get('h', 60), t['t'], t.get('size', T['body']),
                  t.get('color', T['ink']), bold=t.get('bold', False), align=t.get('align', 'r'), anchor='t')
        if t.get('glow', d.get('glow', False)):
            _glow(tb, d.get('glow_color', 'F7F1E4'))
        steps.setdefault(t.get('step', 0), []).append(tb)
    if len(steps) > 1:
        appear_on_click(s, [steps[k] for k in sorted(steps) if k > 0])
    return s


def L_fact(prs, T, d, deck):
    """'הידעת?' – one surprising, verified fact (source in the notes). Optional guess first: the answer
    appears on click. Bright on purpose: it is the slide that wakes the class up."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, d.get('bg', T['accent2']))
    if d.get('img'):
        image(s, d['img'], 0, 0, 360, H)
    x0 = 400 if d.get('img') else 60
    if not d.get('img'):
        circle(s, 70, 150, 230, WHITE)
        text(s, 70, 152, 230, 226, d.get('icon', '🤔'), 110, T['ink'], align='c', anchor='m', nik=False, name='icon')
        x0 = 330
    kick = d.get('kicker', 'הידעת?')
    pw = 16 + len(kick) * 10
    rect(s, W - 50 - pw, 40, pw, 34, WHITE, radius=0.5)
    text(s, W - 50 - pw, 41, pw, 32, kick, 18, T['ink'], bold=True, align='c', anchor='m')
    text(s, x0, 90, W - x0 - 50, 190, d['q'], d.get('size', 38), WHITE, bold=True, anchor='m', spacing=1.05)
    if d.get('answer'):
        rect(s, x0, 300, W - x0 - 50, 150, WHITE, radius=0.15, shadow=False)
        a = text(s, x0 + 16, 306, W - x0 - 82, 138, d['answer'], d.get('asize', 34), T['ink'], bold=True,
                 align='c', anchor='m')
        box = s.shapes[-2]
        appear_on_click(s, [[box, a]])
    if d.get('foot'):
        text(s, x0, 462, W - x0 - 50, 50, d['foot'], T['small'], WHITE, anchor='m')
    return s


# ---------------------------------------------------------------- sketch style (בן, 19.12)
# Paper versions of the layouts that looked "AI": no coloured half-pages, no filled bubbles, no number circles.
def _hline(s, x1, x2, y, color='C9C1AC', width=1):
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y), Pt(x2), Pt(y))
    ln.line.color.rgb = rgb(color)
    ln.line.width = Pt(width)
    return ln


def S_fact(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    text(s, 48, 36, W - 96, 30, d.get('kicker', 'הידעת?'), T['small'], T['accent2'], bold=True)
    x0 = 48
    if d.get('img'):
        image(s, d['img'], 48, 90, 380, 380, contain=True)
        x0 = 48 + 380 + 30
    tw = W - 48 - x0
    text(s, x0, 76, tw, 200, d['q'], min(d.get('size', 38), 34), T['dark'], bold=True, anchor='m', spacing=1.05)
    if d.get('answer'):
        r = rect(s, x0, 300, tw, 130, T['soft'], line=T['accent2'], radius=0.06)
        a = text(s, x0 + 16, 304, tw - 32, 122, d['answer'], min(d.get('asize', 34), 30), T['ink'], bold=True, align='c', anchor='m')
        appear_on_click(s, [[r, a]])
    if d.get('foot'):
        text(s, x0, 450, tw, 44, d['foot'], T['small'] - 2, T['ink'], anchor='m')
    return s


def S_versus(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    cols = [d['right'], d['left']]
    cw = (W - 96 - 40) / 2
    bottom = 440 if d.get('foot') else 490
    groups = []
    for i, c in enumerate(cols):
        x = W - 48 - cw if i == 0 else 48
        col = c.get('color', T['accent'])
        g = [text(s, x, 118, cw, 44, c['head'], T['body'], col, bold=True, align='r', anchor='m'),
             _hline(s, x, x + cw, 166, col, 2)]
        y = 180
        if c.get('img'):
            g.append(image(s, c['img'], x, 180, cw, 150, contain=True))
            y = 344
        g.append(text(s, x, y, cw, bottom - y, c['lines'], T['body'] - 4, T['ink'], align='r', anchor='t', gap=10))
        groups.append(g)
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(W / 2), Pt(124), Pt(W / 2), Pt(bottom - 10))
    ln.line.color.rgb = rgb('C9C1AC'); ln.line.width = Pt(1)
    if d.get('foot'):
        foot_line(s, T, d['foot'])
    if d.get('appear'):
        appear_on_click(s, groups[1:])
    return s


def S_steps(prs, T, d, deck):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    title_bar(s, T, d['title'])
    has_img = bool(d.get('img'))
    tw = (W - 96 - 330) if has_img else (W - 96)
    if has_img:
        image(s, d['img'], 48, 118, 300, 350, contain=True)
    items = d['items']
    rowh = min(80, 350 / len(items))
    groups = []
    for i, it in enumerate(items):
        y = 122 + i * rowh
        n = text(s, W - 48 - 44, y, 44, rowh - 8, f'{i + 1}.', T['body'], T['accent2'], bold=True, align='r', anchor='m', nik=False, name='icon')
        t = text(s, W - 48 - tw, y, tw - 52, rowh - 8, it, T['body'] - 2, T['ink'], anchor='m')
        l = _hline(s, W - 48 - tw, W - 48, y + rowh - 4)
        groups.append([n, t, l])
    if d.get('foot'):
        groups.append([foot_line(s, T, d['foot'])])
    if d.get('appear'):
        appear_on_click(s, groups)
    return s


def S_photo(prs, T, d, deck):
    """Photo inside the frame with a margin (like a picture glued in a notebook), text on the right."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, T['bg'])
    image(s, d['img'], 40, 40, 380, H - 80)
    x0 = 450
    title_bar(s, T, d['title'], y=50, x=x0, w=W - x0 - 40)
    shapes = []
    y = 140
    for ln in d.get('lines', []):
        shapes.append(text(s, x0, y, W - x0 - 40, 70, ln, T['body'] - 2, T['ink'], anchor='t'))
        y += d.get('step', 68)
    if d.get('big'):
        r = rect(s, x0, 390, W - x0 - 40, 96, T['soft'], line=T['accent'], radius=0.06)
        tb = text(s, x0 + 12, 392, W - x0 - 64, 92, d['big'], T['body'] - 2, T['dark'], bold=True, align='c', anchor='m')
        shapes.append([r, tb])
    if d.get('appear'):
        appear_on_click(s, [x if isinstance(x, list) else [x] for x in shapes[1:]] if d['appear'] == 'each' else [shapes[-1] if isinstance(shapes[-1], list) else [shapes[-1]]])
    return s


LAYOUTS = {k[2:]: v for k, v in globals().items() if k.startswith('L_')}
SKETCH = {k[2:]: v for k, v in globals().items() if k.startswith('S_')}


def to_illus(d):
    """בן, 19.12: a "lumda slide" (flow, cards, formula, cycle, stairs, bignum, steps without a picture) becomes
    an illustration slide with the same words. In the spec: illus='sk-l03-needs|leaf-sun' (the Grok illustration,
    then a stand-in picture). The words stay as short heads with one line each."""
    lay = d['layout']
    rows = []
    if lay in ('flow', 'cycle', 'cards'):
        for st in d.get('steps', d.get('items', [])):
            rows.append((st.get('head', ''), st.get('text', '')) if st.get('text') else st.get('head', ''))
    elif lay == 'formula':
        heads = [t['head'] for t in d['terms']]
        res = [t['head'] for t in d['result']]
        op = ' ' + d.get('op', '+') + ' '
        rows = [(t['head'], t.get('text', '')) if t.get('text') else t['head'] for t in d['terms'] + d['result']]
        d.setdefault('big', op.join(heads) + (' = ' if d.get('sign') == '=' else ' ← ') + ' + '.join(res))
    elif lay == 'stairs':
        rows = [(a, b) for a, b in d['items']]
    elif lay == 'bignum':
        rows = [(a, f'{b} {c}'.strip()) for a, b, c in d['items']]
    elif lay == 'steps':
        rows = [f'{i + 1}. {t}' for i, t in enumerate(d['items'])]
    n = len(rows)
    e = dict(layout='illus', title=d['title'], img=d['illus'], lines=rows, appear=d.get('appear', True),
             notes=d.get('notes'), wide=d.get('wide', 0.5), step=d.get('step', 92 if n <= 3 else (80 if n == 4 else 64)))
    for k in ('big', 'foot'):
        if d.get(k):
            e[k] = d[k]
    if d.get('big') and d.get('foot'):
        e.pop('foot')  # one highlighted sentence is enough on a picture slide
    return e


# ---------------------------------------------------------------- build
def build(spec_path, out=None):
    spec = importlib.util.spec_from_file_location('deck', spec_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    deck = mod.DECK
    T = dict(THEMES[deck['track']])
    if deck.get('style', 'sketch') == 'sketch':  # בן, 19.12: הסגנון של כל המצגות
        # בן, 19.12: "המצגת הטובה עם ציורים וחיה" – נייר בהיר, מסגרת דקה, איורי עיפרון. בלי עיגולים ובועות.
        T.update(bg='F4F1E8', soft='E9E4D6', frame='2B3F5C', accent='2B5A8C', accent2='B5523B', sketch=True)
    NIKUD_WORDS.clear()  # בן, 19.12: בלי ניקוד בכלל. nikud_words בקבצים הישנים לא נקרא יותר.
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(W), Pt(H)
    for i, d in enumerate(deck['slides'], 1):
        if d.get('illus'):
            d = to_illus(dict(d))
        fn = SKETCH.get(d['layout']) if T.get('sketch') else None
        s = (fn or LAYOUTS[d['layout']])(prs, T, d, deck)
        # the layout name travels inside the file, so check_deck can count "lumda slides" (rule R10)
        s._element.cSld.set('name', d['layout'] + ('+img' if d.get('img') else ''))
        if T.get('frame'):
            fr = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(14), Pt(14), Pt(W - 28), Pt(H - 28))
            fr.fill.background()
            fr.line.color.rgb = rgb(T['frame'])
            fr.line.width = Pt(1.5)
            fr.name = 'frame'
            _no_shadow(fr)
        if d['layout'] != 'cover':
            page_no(s, T, i)
        fade_transition(s)
        notes(s, d.get('notes'))
    prs.core_properties.title = deck.get('title', '')
    prs.core_properties.language = 'he-IL'
    # check_deck reads the list back from here (R3: listed words pointed, all other words plain)
    prs.core_properties.keywords = 'nikud: '
    # drafts until the teacher approves; then copy to presentations/ (the live site links there)
    out = out or os.path.join(ROOT, 'presentations', 'drafts', deck['id'] + '.pptx')
    prs.save(out)
    return out


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(build(p))
