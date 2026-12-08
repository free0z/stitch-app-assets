# -*- coding: utf-8 -*-
"""Stitch 로 만든 그림을 앱에 넣을 모양으로 — 바탕 빼기·자르기·크기 줄이기.

  cut     단색(보통 자홍 #FF00FF) 바탕 그림에서 바탕을 투명으로 빼고, 그림 덩어리를 위→아래, 왼→오 순서로 잘라 WebP 로
          python assets.py cut sheet.png out/ home,search,settings --size 256 [--keep-tile] [--fill F1ECE2] [--tol 70]
          · 바탕색은 그림 테두리에서 잡는다(Stitch 는 자홍을 조금씩 다르게 칠함 — 탁한 분홍도 됨)
          · 바탕은 테두리에서 이어진 곳만 뺀다(그림 안의 분홍은 남음). 바탕에 진 그림자는 반투명 검은 그림자로
          · --keep-tile: 투명 대신 --fill 색으로 채움
          · 그림 하나짜리 파일이면 이름 하나만. 이름 자리에 - 를 쓰면 그 칸은 건너뜀
  shrink  배경·장면 그림을 화면 크기로 줄여 WebP 로(투명 유지)
          python assets.py shrink big.png out/bg-home.webp --max 1440 [--quality 80]
  selftest  가짜 그림으로 cut·shrink 가 맞게 도는지 확인

필요한 것: Python 3.9+, Pillow, numpy (pip install pillow numpy)
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image


def bg_color(a):
    """테두리 픽셀의 중앙값 = 바탕색"""
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return np.median(edge, axis=0)


def key_out(rgb, tol=70):
    """RGB 배열 → RGBA 배열. 테두리에서 이어진 바탕은 투명, 바탕 위 그림자는 반투명 검정, 가장자리 번짐은 걷음."""
    a = rgb.astype(np.float32)
    bg = bg_color(a)
    dist = np.linalg.norm(a - bg, axis=2)
    k = (a @ bg) / float(bg @ bg)                          # 바탕색의 몇 배 밝기인가
    resid = np.linalg.norm(a - k[..., None] * bg, axis=2)  # 바탕색을 어둡게 한 것과 얼마나 다른가
    is_bg = dist < tol
    is_shadow = (resid < 45) & (k > 0.15) & (k < 0.97)
    cand = is_bg | is_shadow
    # 테두리에서 시작해 cand 안으로만 번지는 채우기(그림 안의 비슷한 색은 남김)
    region = np.zeros_like(cand)
    region[0], region[-1], region[:, 0], region[:, -1] = cand[0], cand[-1], cand[:, 0], cand[:, -1]
    while True:
        grow = region.copy()
        grow[1:] |= region[:-1]; grow[:-1] |= region[1:]; grow[:, 1:] |= region[:, :-1]; grow[:, :-1] |= region[:, 1:]
        grow &= cand
        if (grow == region).all():
            break
        region = grow
    alpha = np.full(dist.shape, 255, np.float32)
    out = a.copy()
    alpha[region & is_bg] = 0
    sh = region & is_shadow & ~is_bg
    alpha[sh] = np.clip((1 - k[sh]) * 230, 0, 200)
    out[sh] = 0
    # 가장자리 2px: 바탕색이 섞인 번짐은 투명 쪽으로
    near = region.copy()
    for _ in range(2):
        n = near.copy()
        n[1:] |= near[:-1]; n[:-1] |= near[1:]; n[:, 1:] |= near[:, :-1]; n[:, :-1] |= near[:, 1:]
        near = n
    fringe = near & ~region & (dist < tol * 2.2)
    alpha[fringe] = np.minimum(alpha[fringe], (dist[fringe] - tol) / (tol * 1.2) * 255)
    return np.dstack([out, np.clip(alpha, 0, 255)]).astype(np.uint8)


def find_boxes(alpha, min_px=40):
    """보이는 픽셀의 줄 띠 → 띠마다 칸 띠. 위→아래, 왼→오."""
    vis = alpha > 24
    boxes = []
    for y0, y1 in _runs(vis.any(axis=1), min_px):
        for x0, x1 in _runs(vis[y0:y1].any(axis=0), min_px):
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


def cut(src, outdir, names, size=256, keep_tile=False, fill='F1ECE2', quality=88, tol=70):
    rgba = key_out(np.asarray(Image.open(src).convert('RGB')), tol)
    boxes = find_boxes(rgba[..., 3])
    if len(boxes) != len(names):
        print(f'주의: 찾은 그림 {len(boxes)}개, 이름 {len(names)}개 — 순서를 눈으로 확인하세요', file=sys.stderr)
    os.makedirs(outdir, exist_ok=True)
    im = Image.fromarray(rgba, 'RGBA')
    bg = tuple(int(fill[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    made = []
    for box, name in zip(boxes, names):
        if name == '-':
            continue
        t = im.crop(box)
        if t.getbbox():
            t = t.crop(t.getbbox())
        side = int(max(t.size) * 1.04)  # 가장자리 숨 쉴 틈
        sq = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        sq.alpha_composite(t, ((side - t.size[0]) // 2, (side - t.size[1]) // 2))
        if keep_tile:
            base = Image.new('RGBA', sq.size, bg)
            base.alpha_composite(sq)
            sq = base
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
    tmp = tempfile.mkdtemp()
    for bgc in [(255, 0, 255), (212, 86, 171)]:  # 자홍, 탁한 분홍(Stitch 가 가끔 칠함)
        sheet = Image.new('RGB', (900, 320), bgc)
        d = ImageDraw.Draw(sheet)
        for i in range(3):
            x = 40 + i * 290
            d.ellipse((x + 20, 250, x + 220, 290), fill=tuple(int(c * 0.55) for c in bgc))  # 바탕에 진 그림자
            d.rounded_rectangle((x, 40, x + 240, 260), 30, fill=(241, 236, 226))
            d.ellipse((x + 60, 100, x + 180, 220), fill=(240, 150, 200))  # 그림 안의 분홍 — 남아야 함
        p = os.path.join(tmp, 'sheet.png')
        sheet.save(p)
        made = cut(p, tmp, ['a', 'b', 'c'], size=64)
        assert len(made) == 3, made
        a = Image.open(made[0])
        assert a.size == (64, 64) and a.mode == 'RGBA'
        assert a.getpixel((1, 1))[3] == 0, '바탕이 투명해야 함'
        assert a.getpixel((32, 28))[3] == 255, '그림 안 분홍은 남아야 함'
        sh = [px for px in a.getdata() if 0 < px[3] < 255 and px[:3] == (0, 0, 0)]
        assert sh, '그림자는 반투명 검정으로'
    made = cut(p, tmp, ['x', '-', 'z'], size=64, keep_tile=True)
    assert len(made) == 2 and Image.open(made[0]).convert("RGBA").getpixel((1, 1))[3] == 255
    shrink(p, os.path.join(tmp, 's.webp'), max_side=300)
    assert Image.open(os.path.join(tmp, 's.webp')).size == (300, 107)
    print('selftest ok')


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('cut')
    c.add_argument('sheet'); c.add_argument('outdir'); c.add_argument('names')
    c.add_argument('--size', type=int, default=256)
    c.add_argument('--keep-tile', action='store_true')
    c.add_argument('--fill', default='F1ECE2')
    c.add_argument('--quality', type=int, default=88)
    c.add_argument('--tol', type=int, default=70)
    s = sub.add_parser('shrink')
    s.add_argument('src'); s.add_argument('dst')
    s.add_argument('--max', type=int, default=1440)
    s.add_argument('--quality', type=int, default=80)
    sub.add_parser('selftest')
    a = ap.parse_args()
    if a.cmd == 'cut':
        cut(a.sheet, a.outdir, a.names.split(','), a.size, a.keep_tile, a.fill, a.quality, a.tol)
    elif a.cmd == 'shrink':
        shrink(a.src, a.dst, a.max, a.quality)
    else:
        selftest()


if __name__ == '__main__':
    main()
