# -*- coding: utf-8 -*-
"""Stitch 로 만든 그림을 앱에 넣을 모양으로 — 시트 자르기·투명 처리·크기 줄이기.

  cut     자홍(#FF00FF) 바탕 시트에서 그림 덩어리를 위→아래, 왼→오 순서로 찾아 하나씩 잘라 WebP 로
          python assets.py cut sheet.png out/ home,search,settings --size 256 [--keep-tile] [--fill F1ECE2]
          · 기본: 자홍을 투명으로(가장자리 분홍 번짐까지), 정사각형 가운데 맞춤
          · --keep-tile: 둥근 칸 모양 그대로, 바깥은 --fill 색으로 채움(투명 없이)
          · 이름 자리에 - 를 쓰면 그 칸은 건너뜀
  shrink  배경·장면 그림을 화면 크기로 줄여 WebP 로(투명 유지)
          python assets.py shrink big.png out/bg-home.webp --max 1440 [--quality 80]
  selftest  가짜 시트를 만들어 cut 이 칸 3개를 찾는지 확인(Pillow 만 있으면 됨)

필요한 것: Python 3.9+, Pillow (pip install pillow)
"""
import argparse
import os
import sys

from PIL import Image


def is_mag(p):
    r, g, b = p[:3]
    return r > 180 and b > 180 and g < 110


def is_pinkish(p):
    """그림 가장자리에서 자홍과 반쯤 섞인 분홍 — 투명/채움 대상"""
    r, g, b = p[:3]
    return r > 200 and b > 170 and g < min(r, b) - 35


def shadow_alpha(p):
    """자홍 바탕에 진 그림자(어두운 자홍) → 반투명 검정의 알파. 그림자가 아니면 None"""
    r, g, b = p[:3]
    if min(r, b) - g > 70 and abs(r - b) < 70:
        return max(0, min(200, int((235 - max(r, b)) * 1.6)))
    return None


def find_boxes(im, min_px=40, step=4):
    """자홍이 아닌 픽셀의 줄 띠 → 띠마다 칸 띠. 위→아래, 왼→오 순서."""
    w, h = im.size
    px = im.load()
    rows = [any(not is_mag(px[x, y]) for x in range(0, w, step)) for y in range(h)]
    boxes = []
    for y0, y1 in _runs(rows, min_px):
        cols = [any(not is_mag(px[x, yy]) for yy in range(y0, y1, step)) for x in range(w)]
        for x0, x1 in _runs(cols, min_px):
            boxes.append((x0, y0, x1, y1))
    return boxes


def _runs(flags, min_len):
    out, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j < n and flags[j]:
                j += 1
            if j - i > min_len:
                out.append((i, j))
            i = j
        i += 1
    return out


def cut(src, outdir, names, size=256, keep_tile=False, fill='F1ECE2', quality=88):
    im = Image.open(src).convert('RGBA')
    boxes = find_boxes(im)
    if len(boxes) != len(names):
        print(f'주의: 찾은 칸 {len(boxes)}개, 이름 {len(names)}개 — 순서를 눈으로 확인하세요', file=sys.stderr)
    os.makedirs(outdir, exist_ok=True)
    bg = tuple(int(fill[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    made = []
    for box, name in zip(boxes, names):
        if name == '-':
            continue
        t = im.crop(box)
        px = t.load()
        for y in range(t.size[1]):
            for x in range(t.size[0]):
                p = px[x, y]
                if is_mag(p) or is_pinkish(p):
                    px[x, y] = bg if keep_tile else (0, 0, 0, 0)
                elif not keep_tile:
                    a = shadow_alpha(p)
                    if a is not None:
                        px[x, y] = (0, 0, 0, a)  # 자홍 그림자 → 검은 반투명 그림자
        if not keep_tile and t.getbbox():
            t = t.crop(t.getbbox())  # 투명 여백 걷기
        side = max(t.size)
        sq = Image.new('RGBA', (side, side), bg if keep_tile else (0, 0, 0, 0))
        sq.paste(t, ((side - t.size[0]) // 2, (side - t.size[1]) // 2), t)
        path = os.path.join(outdir, f'{name}.webp')
        sq.resize((size, size), Image.LANCZOS).save(path, 'WEBP', quality=quality, method=6)
        made.append(path)
        print(name, box, '->', path)
    return made


def shrink(src, dst, max_side=1440, quality=80):
    im = Image.open(src)
    im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
    if max(im.size) > max_side:
        k = max_side / max(im.size)
        im = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    im.save(dst, 'WEBP', quality=quality, method=6)
    print(src, '->', dst, im.size, f'{os.path.getsize(dst) // 1024}KB')


def selftest():
    import tempfile
    from PIL import ImageDraw
    sheet = Image.new('RGB', (900, 320), (255, 0, 255))
    d = ImageDraw.Draw(sheet)
    for i in range(3):
        x = 40 + i * 290
        d.rounded_rectangle((x, 40, x + 240, 280), 30, fill=(241, 236, 226))
        d.ellipse((x + 60, 100, x + 180, 220), fill=(40 + i * 80, 120, 200))
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, 'sheet.png')
    sheet.save(p)
    made = cut(p, tmp, ['a', 'b', 'c'], size=64)
    assert len(made) == 3, made
    a = Image.open(made[0])
    assert a.size == (64, 64) and a.mode == 'RGBA'
    assert a.getpixel((0, 0))[3] == 0 and a.getpixel((32, 32))[3] == 255  # 둥근 모서리 밖은 투명, 안은 그대로
    made = cut(p, tmp, ['x', '-', 'z'], size=64, keep_tile=True)
    assert len(made) == 2
    shrink(p, os.path.join(tmp, 's.webp'), max_side=300)
    assert Image.open(os.path.join(tmp, 's.webp')).size == (300, 107)
    assert shadow_alpha((150, 10, 150)) > 100 and shadow_alpha((245, 220, 225)) is None and shadow_alpha((240, 170, 170)) is None
    print('selftest ok')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('cut')
    c.add_argument('sheet'); c.add_argument('outdir'); c.add_argument('names')
    c.add_argument('--size', type=int, default=256)
    c.add_argument('--keep-tile', action='store_true')
    c.add_argument('--fill', default='F1ECE2')
    c.add_argument('--quality', type=int, default=88)
    s = sub.add_parser('shrink')
    s.add_argument('src'); s.add_argument('dst')
    s.add_argument('--max', type=int, default=1440)
    s.add_argument('--quality', type=int, default=80)
    sub.add_parser('selftest')
    a = ap.parse_args()
    if a.cmd == 'cut':
        cut(a.sheet, a.outdir, a.names.split(','), a.size, a.keep_tile, a.fill, a.quality)
    elif a.cmd == 'shrink':
        shrink(a.src, a.dst, a.max, a.quality)
    else:
        selftest()


if __name__ == '__main__':
    main()
