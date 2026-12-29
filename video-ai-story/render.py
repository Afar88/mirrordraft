#!/usr/bin/env python3
"""MirrorDraft AI-story clip — frame renderer. 1280x720 @ 24fps."""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1280, 720, 24
BG = (10, 13, 26)
CREAM = (245, 240, 232)
VIOLET = (176, 106, 245)
ORANGE = (255, 138, 61)
RED = (235, 84, 84)
GREEN = (97, 214, 140)
DIM = (140, 148, 178)

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, 'frames')
SC = os.path.join(BASE, 'scenes')
FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FS = '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'

def font(path, size): return ImageFont.truetype(path, size)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(t): return t * t * (3 - 2 * t)
def fadein(t, start, dur): return clamp((t - start) / dur)

def new_frame():
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    # subtle violet-orange corner glow
    glow = Image.new('RGB', (W, H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-200, H-300, 400, H+200], fill=(48, 26, 66))
    gd.ellipse([W-350, -250, W+250, 300], fill=(66, 34, 20))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    return Image.blend(img, glow, 0.55), ImageDraw.Draw(img if False else glow)

def frame_base():
    img = Image.new('RGB', (W, H), BG)
    glow = Image.new('RGB', (W, H), (0,0,0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-250, H-320, 380, H+180], fill=(46, 24, 64))
    gd.ellipse([W-380, -260, W+220, 290], fill=(64, 32, 18))
    glow = glow.filter(ImageFilter.GaussianBlur(130))
    out = Image.blend(img, Image.composite(glow, img, glow.convert('L')), 0.0)
    # simpler: screen blend
    base = Image.new('RGB', (W, H), BG)
    base = Image.blend(base, glow, 0.35)
    return base

def center_text(d, y, text, fnt, fill, alpha=1.0):
    if alpha <= 0: return
    bbox = d.textbbox((0, 0), text, font=fnt)
    w = bbox[2] - bbox[0]
    x = (W - w) / 2
    if alpha >= 1:
        d.text((x, y), text, font=fnt, fill=fill)
    else:
        layer = Image.new('RGBA', (W, H), (0,0,0,0))
        ld = ImageDraw.Draw(layer)
        ld.text((x, y), text, font=fnt, fill=fill + (int(255*alpha),))
        return layer

def wrap(d, text, fnt, maxw):
    words = text.split()
    lines, cur = [], ''
    for wd in words:
        test = (cur + ' ' + wd).strip()
        if d.textbbox((0,0), test, font=fnt)[2] <= maxw: cur = test
        else:
            if cur: lines.append(cur)
            cur = wd
    if cur: lines.append(cur)
    return lines

def render_scene(sid, dur, draw_fn):
    n = int(dur * FPS)
    outdir = os.path.join(FRAMES, sid)
    os.makedirs(outdir, exist_ok=True)
    for i in range(n):
        t = i / FPS
        img = frame_base()
        ov = Image.new('RGBA', (W, H), (0,0,0,0))
        d = ImageDraw.Draw(ov)
        draw_fn(d, t, dur)
        img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
        img.save(os.path.join(outdir, f'f{i:04d}.png'))
    print('rendered', sid, n, 'frames')

def lines_block(d, lines, fnt, y0, lh, fill, alpha=1.0):
    for j, ln in enumerate(lines):
        bbox = d.textbbox((0,0), ln, font=fnt)
        x = (W - (bbox[2]-bbox[0])) / 2
        c = fill + (int(255*clamp(alpha)),) if alpha < 1 else fill + (255,)
        d.text((x, y0 + j*lh), ln, font=fnt, fill=c)

# ---- S1: hook — 5 hours / 11 decisions ----
def s1(d, t, dur):
    a = fadein(t, 0.2, 0.8)
    fbig = font(FB, 150)
    if a > 0:
        bbox = d.textbbox((0,0), '5 hours', font=fbig)
        d.text(((W-(bbox[2]-bbox[0]))/2, 180), '5 hours', font=fbig, fill=CREAM+(int(255*ease(a)),))
    a2 = fadein(t, 1.6, 0.8)
    if a2 > 0:
        fmid = font(FB, 74)
        bbox = d.textbbox((0,0), '11 human decisions', font=fmid)
        d.text(((W-(bbox[2]-bbox[0]))/2, 420), '11 human decisions', font=fmid, fill=VIOLET+(int(255*ease(a2)),))
    a3 = fadein(t, 3.4, 0.9)
    if a3 > 0:
        fsm = font(FS, 34)
        bbox = d.textbbox((0,0), 'the honest build story', font=fsm)
        d.text(((W-(bbox[2]-bbox[0]))/2, 570), 'the honest build story', font=fsm, fill=DIM+(int(255*ease(a3)),))

# ---- S2: falsification — role order trap ----
def s2(d, t, dur):
    fmid = font(FB, 64)
    a = fadein(t, 0.2, 0.7)
    if a:
        txt = 'step one wasn\u2019t code'
        bbox = d.textbbox((0,0), txt, font=fmid)
        d.text(((W-(bbox[2]-bbox[0]))/2, 120), txt, font=fmid, fill=CREAM+(int(255*ease(a)),))
    a2 = fadein(t, 1.2, 0.8)
    if a2:
        fb2 = font(FB, 88)
        txt = 'role order \u2260 draft order'
        bbox = d.textbbox((0,0), txt, font=fb2)
        d.text(((W-(bbox[2]-bbox[0]))/2, 260), txt, font=fb2, fill=ORANGE+(int(255*ease(a2)),))
    a3 = fadein(t, 3.4, 1.0)
    if a3:
        fw = font(FS, 33)
        lines = ['the public data stored picks wrong —', 'a trap that corrupts every metric silently']
        for j, ln in enumerate(lines):
            bbox = d.textbbox((0,0), ln, font=fw)
            d.text(((W-(bbox[2]-bbox[0]))/2, 470+j*48), ln, font=fw, fill=DIM+(int(255*ease(a3)),))
    # strike-through animation on 'role order'
    a4 = fadein(t, 5.6, 0.5)
    if a4:
        fw2 = font(FB, 88)
        txt = 'role order'
        bbox = d.textbbox((0,0), txt, font=fw2)
        tw = bbox[2]-bbox[0]
        x0 = (W - (d.textbbox((0,0), 'role order \u2260 draft order', font=fw2)[2]) ) / 2
        prog = ease(a4)
        d.line([x0, 310, x0 + tw*prog, 310], fill=RED+(255,), width=7)

# ---- S3: the deletion ----
def s3(d, t, dur):
    a = fadein(t, 0.2, 0.7)
    if a:
        fm = font(FB, 58)
        txt = 'caught by one impossible number'
        bbox = d.textbbox((0,0), txt, font=fm)
        d.text(((W-(bbox[2]-bbox[0]))/2, 110), txt, font=fm, fill=CREAM+(int(255*ease(a)),))
    # red deletion lines
    a2 = fadein(t, 1.6, 0.8)
    if a2:
        fd = font(FR, 30)
        dels = ['- draft_order_correlation()  [wrong data]', '- first_pick_rotation()      [wrong data]', '- sequencing_score()         [deleted]']
        for j, ln in enumerate(dels):
            aa = fadein(t, 1.8 + j*0.55, 0.5)
            if aa:
                d.text((250, 240+j*62), ln, font=fd, fill=RED+(int(230*aa),))
    a3 = fadein(t, 4.6, 0.9)
    if a3:
        fb = font(FB, 52)
        txt = 'the best commit is a deletion'
        bbox = d.textbbox((0,0), txt, font=fb)
        d.text(((W-(bbox[2]-bbox[0]))/2, 520), txt, font=fb, fill=GREEN+(int(255*ease(a3)),))

# ---- S4: GRID data ----
def s4(d, t, dur):
    a = fadein(t, 0.2, 0.7)
    if a:
        fb = font(FB, 140)
        txt = '745'
        bbox = d.textbbox((0,0), txt, font=fb)
        d.text(((W-(bbox[2]-bbox[0]))/2 - 150, 150), txt, font=fb, fill=CREAM+(int(255*ease(a)),))
        fs = font(FS, 38)
        d.text(((W-(bbox[2]-bbox[0]))/2 + (bbox[2]-bbox[0]) - 120, 260), 'pro series', font=fs, fill=DIM+(int(255*ease(a)),))
    a2 = fadein(t, 1.8, 0.8)
    if a2:
        fo = font(FB, 72)
        txt = '37 min \u2192 2 min'
        bbox = d.textbbox((0,0), txt, font=fo)
        d.text(((W-(bbox[2]-bbox[0]))/2, 430), txt, font=fo, fill=VIOLET+(int(255*ease(a2)),))
    a3 = fadein(t, 3.4, 0.8)
    if a3:
        fs2 = font(FS, 32)
        txt = 'official GRID event feeds, true pick-and-ban order'
        bbox = d.textbbox((0,0), txt, font=fs2)
        d.text(((W-(bbox[2]-bbox[0]))/2, 580), txt, font=fs2, fill=DIM+(int(255*ease(a3)),))

# ---- S5: Junie catches bugs (screenshots) ----
def s5(d, t, dur):
    shot_path = os.path.join(SC, 'junie-working.png')
    if os.path.exists(shot_path):
        shot = Image.open(shot_path).convert('RGBA')
        scale = 860 / shot.width
        shot = shot.resize((860, int(shot.height*scale)))
        if shot.height > 480:
            scale = 480 / shot.height
            shot = shot.resize((int(shot.width*scale), 480))
        # framed card
        card = Image.new('RGBA', (shot.width+16, shot.height+16), (30, 34, 54, 255))
        card.paste(shot, (8, 8))
        a = fadein(t, 0.5, 1.0)
        if a:
            xx = int((W - card.width)/2)
            yy = 90
            tmp = Image.new('RGBA', (W, H), (0,0,0,0))
            tmp.paste(card, (xx, yy))
            if a < 1:
                tmp.putalpha(tmp.getchannel('A').point(lambda v: int(v*a)))
            d._image.alpha_composite(tmp)
    a2 = fadein(t, 2.6, 0.8)
    if a2:
        fb = font(FB, 54)
        txt = 'a second AI caught two real bugs'
        bbox = d.textbbox((0,0), txt, font=fb)
        d.text(((W-(bbox[2]-bbox[0]))/2, 590), txt, font=fb, fill=ORANGE+(int(255*ease(a2)),))

# ---- S6: honest artifacts ----
def s6(d, t, dur):
    a = fadein(t, 0.3, 0.8)
    if a:
        fm = font(FB, 56)
        lines = ['the dead ends stayed in', 'the session captures']
        for j, ln in enumerate(lines):
            bbox = d.textbbox((0,0), ln, font=fm)
            d.text(((W-(bbox[2]-bbox[0]))/2, 190+j*78), ln, font=fm, fill=CREAM+(int(255*ease(a)),))
    a2 = fadein(t, 2.6, 1.0)
    if a2:
        fs = font(FS, 40)
        txt = 'an honest artifact beats a clean transcript'
        bbox = d.textbbox((0,0), txt, font=fs)
        d.text(((W-(bbox[2]-bbox[0]))/2, 460), txt, font=fs, fill=VIOLET+(int(255*ease(a2)),))

# ---- S7: close ----
def s7(d, t, dur):
    a = fadein(t, 0.2, 0.9)
    if a:
        fb = font(FB, 96)
        txt = 'MirrorDraft'
        bbox = d.textbbox((0,0), txt, font=fb)
        d.text(((W-(bbox[2]-bbox[0]))/2, 170), txt, font=fb, fill=CREAM+(int(255*ease(a)),))
    a2 = fadein(t, 1.4, 1.0)
    if a2:
        fs = font(FS, 38)
        lines = ['built by AI — directed by a human', 'verified in public']
        for j, ln in enumerate(lines):
            bbox = d.textbbox((0,0), ln, font=fs)
            col = VIOLET if j == 0 else ORANGE
            d.text(((W-(bbox[2]-bbox[0]))/2, 380+j*60), ln, font=fs, fill=col+(int(255*ease(a2)),))
    a3 = fadein(t, 4.0, 1.0)
    if a3:
        fs2 = font(FS, 25)
        txt = 'github.com/Afar88/mirrordraft — every claim in the commit history'
        bbox = d.textbbox((0,0), txt, font=fs2)
        d.text(((W-(bbox[2]-bbox[0]))/2, 620), txt, font=fs2, fill=DIM+(int(255*ease(a3)),))

SCENES = [
    ('S1', 7.0, s1), ('S2', 12.7, s2), ('S3', 9.3, s3), ('S4', 9.2, s4),
    ('S5', 10.2, s5), ('S6', 8.3, s6), ('S7', 8.1, s7),
]

if __name__ == '__main__':
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for sid, dur, fn in SCENES:
        if only and sid != only: continue
        render_scene(sid, dur + 0.35, fn)  # small tail pad
    print('all scenes rendered')
