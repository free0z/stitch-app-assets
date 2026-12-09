# -*- coding: utf-8 -*-
"""에셋 표 한 파일(assets.json)로 Stitch 생성 → 받기 → 이름 맞추기 → 오리기 → 붙일 목록(manifest)까지.

  python pipeline.py check [design/assets.json]    처음 한 번: Pillow·numpy·키·Stitch 연결 → API 길인지 손 길인지
  python pipeline.py plan  design/assets.json      아직 없는 그림을 시트로 나누고 프롬프트를 보여 줌(만들지 않음 — 손 길은 이걸 웹에 붙여 넣음)
  python pipeline.py make  design/assets.json      아직 없는 그림만 시트로 묶어 Stitch 로 만들고 받음(다시 돌리면 빠진 것만)
  python pipeline.py add   design/assets.json 시트.png [file1,file2]   손 길: 웹에서 받은 시트를 빠진 그림 순서대로 잘라 넣음
  python pipeline.py match design/assets.json      받은 그림(raw_dir/items) + 눈으로 볼 review.png
  python pipeline.py cut   design/assets.json      짝대로 오려 out_dir 에 WebP, manifest.json(이름 → 파일) 작성
  python pipeline.py all   design/assets.json      make → match → cut
  python pipeline.py selftest                       Stitch 없이 match·cut 시험

assets.json 꼴:
{
  "title": "My app assets",            Stitch 프로젝트 이름(처음 만들 때)
  "project": "",                       비우면 만들고 여기에 적어 둠
  "style": "Style: cute …, no text.",  공통 꼬리말(화풍)
  "raw_dir": "design/stitch",          받은 원본(앱 빌드에 안 들어감)
  "out_dir": "src/assets/icons",       앱 그림 폴더
  "size": 128, "per_sheet": 6, "parallel": 3,
  "items": [ {"file": "feed", "desc": "a pet food bowl full of food", "names": ["먹이 주기"]}, … ]
}
- names = 앱 코드에서 이 그림을 쓸 이름들(같은 그림을 여러 이름이 같이 씀). manifest.json 이 {이름: 파일 경로}.
- Stitch 는 한 번에 시트 3장 안팎까지 동시에 잘 만든다(사용자 경험, 2026-12-09). 짧은 시간에 너무 많이 만들면
  그림이 안 나온다(Stitch 는 오류 없이 「만들었다」고 답하고 배치 화면에 깨진 그림만 남김). 받은 그림은 바로
  raw_dir/items/<file>.png 로 모이고 덮어쓰지 않으니, 시간을 두고 make 를 다시 돌리면 빠진 것만 만든다.
- 시도마다 raw_dir/tries/<시각>_sheetNN/ 에 응답 원본, raw_dir/_log.jsonl 에 한 줄(시각·요청·받음·걸린 초).
"""
import glob
import json
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STOP = set('a an the of with and for small single cute pastel in on icon soft clay style hand drawn sticker few one image'.split())


def words(t):
    return {w for w in re.findall(r'[a-z]+', (t or '').lower()) if w not in STOP and len(w) > 2}


def load(path):
    cfg = json.load(open(path, encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(path))
    for k in ('raw_dir', 'out_dir'):
        cfg[k] = os.path.normpath(os.path.join(base, cfg[k]))
    cfg.setdefault('size', 128); cfg.setdefault('per_sheet', 6); cfg.setdefault('parallel', 3)
    cfg['_path'] = path
    return cfg


def sheets(cfg, items=None):
    it, n = cfg['items'] if items is None else items, cfg['per_sheet']
    return {f'sheet{k // n + 1:02d}': it[k:k + n] for k in range(0, len(it), n)}


def item_path(cfg, x):
    return os.path.join(cfg['raw_dir'], 'items', x['file'] + '.png')


def missing(cfg):
    return [x for x in cfg['items'] if not os.path.exists(item_path(cfg, x))]


def prompt(cfg, items):
    body = ' '.join(f'{i + 1}) {x["desc"]}.' for i, x in enumerate(items))
    return (f'An icon gallery screen showing {len(items)} large illustrated icons in a grid on a solid flat magenta (#FF00FF) '
            f'background: {body} No text. {cfg.get("style", "")}').strip()


def log_try(cfg, rec):
    """시도마다 한 줄(시각·요청 수·받은 수·오류) — Stitch 한도를 재는 자료"""
    os.makedirs(cfg['raw_dir'], exist_ok=True)
    with open(os.path.join(cfg['raw_dir'], '_log.jsonl'), 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def pair(items, folder):
    """한 시도 폴더의 받은 그림 ↔ 항목. Stitch 는 순서를 바꿔 보낼 때가 있어 설명 낱말로 맞춘다."""
    fs = sorted(glob.glob(os.path.join(folder, '0*.png')))
    if not fs:
        return {}
    titles = [os.path.basename(f)[3:-4].replace('-', ' ') for f in fs]
    r = os.path.join(folder, '_response.json')
    if os.path.exists(r):
        g = json.load(open(r, encoding='utf-8'))
        full = [s.get('title', '') for oc in g.get('outputComponents', []) for s in (oc.get('design') or {}).get('screens', []) if s.get('screenType') == 'IMAGE']
        if len(full) == len(fs):
            titles = full
    if all(not words(t) for t in titles):  # 설명 없음 = 요청한 순서
        return {x['file']: fs[k] for k, x in enumerate(items[:len(fs)])}
    out, used = {}, set()
    for x in items:
        best = max(((len(words(x['desc']) & words(t)), j) for j, t in enumerate(titles) if j not in used), default=(0, None))
        if best[1] is not None and best[0] > 0:
            used.add(best[1]); out[x['file']] = fs[best[1]]
    return out


def collect(cfg, items, folder):
    """시도 폴더에서 받은 그림을 items/<file>.png 로 — 이미 있는 그림은 덮지 않는다(지난번 성공을 지키려고)."""
    import shutil
    got = 0
    for x in items:
        src = pair(items, folder).get(x['file'])
        dst = item_path(cfg, x)
        if src and not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst); got += 1
    return got


def cmd_plan(cfg):
    todo = missing(cfg)
    print(f'아직 없는 그림 {len(todo)}/{len(cfg["items"])}개\n')
    for name, items in sheets(cfg, todo).items():
        print(f'== {name} ({len(items)}개)\n{prompt(cfg, items)}\n')


def cmd_make(cfg):
    import stitch_fetch as sf
    st0 = sf.Stitch()
    if not cfg.get('project'):
        cfg['project'] = st0.call('create_project', {'title': cfg.get('title', 'app assets')})['name'].split('/')[-1]
        raw = json.load(open(cfg['_path'], encoding='utf-8')); raw['project'] = cfg['project']
        json.dump(raw, open(cfg['_path'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('Stitch 프로젝트', cfg['project'], '(assets.json 에 적음)')
        time.sleep(5)  # 막 만든 프로젝트에 바로 요청하면 거절될 때가 있음
    todo = sheets(cfg, missing(cfg))
    stamp = time.strftime('%Y-%m-%d_%H%M')
    print(f'아직 없는 그림 {sum(map(len, todo.values()))}개 → 시트 {len(todo)}장 (동시에 {cfg["parallel"]}장씩)')
    gate = threading.Semaphore(cfg['parallel'])

    def run(name, items):
        with gate:
            out = os.path.join(cfg['raw_dir'], 'tries', f'{stamp}_{name}')  # 시도마다 새 폴더(지난 결과를 지우지 않음)
            os.makedirs(out, exist_ok=True)
            got, err, t0 = 0, '', time.time()
            try:
                s = sf.Stitch()
                g = s.call('generate_screen_from_text', {'projectId': cfg['project'], 'prompt': prompt(cfg, items), 'deviceType': 'DESKTOP'})
                json.dump(g, open(os.path.join(out, '_response.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                sf.save_all(s, g, out)
                got = collect(cfg, items, out)
            except Exception as e:  # 시트 하나가 실패해도 나머지는 계속
                err = str(e)[:200]
            log_try(cfg, {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'sheet': os.path.basename(out), 'want': len(items),
                          'got': got, 'sec': round(time.time() - t0), 'parallel': cfg['parallel'], 'error': err})
            print(f'[{name}] {got}/{len(items)} {err}')

    ts = [threading.Thread(target=run, args=t) for t in todo.items()]
    for t in ts: t.start()
    for t in ts: t.join()
    left = missing(cfg)
    if left:
        print(f'아직 없음 {len(left)}개:', ', '.join(x['file'] for x in left),
              '— Stitch 가 그림을 못 만들면(배치 화면에 깨진 그림) 오류 없이 「만들었다」고 답한다. 한도로 보이니 시간을 두고 make 를 다시 — 없는 것만 만든다. 그동안 그 자리는 원래 그림/이모지.')


def cmd_match(cfg):
    from PIL import Image, ImageDraw
    pairs = {x['file']: item_path(cfg, x) for x in cfg['items'] if os.path.exists(item_path(cfg, x))}
    json.dump(pairs, open(os.path.join(cfg['raw_dir'], '_match.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 눈으로 확인할 표: 그림 + 붙일 이름
    items = [x for x in cfg['items'] if x['file'] in pairs]
    W, C = 170, 6
    sheet = Image.new('RGB', (C * W, max(1, (len(items) + C - 1) // C) * (W + 34)), 'white')
    dr = ImageDraw.Draw(sheet)
    for i, x in enumerate(items):
        im = Image.open(pairs[x['file']]).convert('RGB'); im.thumbnail((W - 10, W - 10))
        X, Y = (i % C) * W, (i // C) * (W + 34)
        sheet.paste(im, (X + 5, Y + 5)); dr.text((X + 5, Y + W), x['file'][:26], fill='black')
    rv = os.path.join(cfg['raw_dir'], 'review.png'); sheet.save(rv)
    miss = [x['file'] for x in cfg['items'] if x['file'] not in pairs]
    print(f'짝 {len(pairs)}/{len(cfg["items"])} — 그림과 이름이 맞는지 눈으로: {rv}')
    if miss:
        print('그림 없음:', ', '.join(miss))
    return pairs


def cmd_cut(cfg):
    import assets
    mp = os.path.join(cfg['raw_dir'], '_match.json')
    pairs = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else cmd_match(cfg)
    manifest = {}
    for x in cfg['items']:
        src = pairs.get(x['file'])
        if not src:
            continue
        assets.cut(src, cfg['out_dir'], [x['file']], size=cfg['size'])
        path = os.path.join(cfg['out_dir'], x['file'] + '.webp')
        for n in x.get('names') or [x['file']]:
            manifest[n] = os.path.relpath(path, os.path.dirname(os.path.abspath(cfg['_path']))).replace('\\', '/')
    os.makedirs(cfg['out_dir'], exist_ok=True)  # 그림이 하나도 없어도 빈 manifest 를 남김(앱은 이모지 그대로)
    mf = os.path.join(cfg['out_dir'], 'manifest.json')
    json.dump(manifest, open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    names = [n for x in cfg['items'] for n in (x.get('names') or [x['file']])]
    print(f'오림 {len(set(manifest.values()))}장, 이름 {len(manifest)}/{len(names)} → {mf}')
    print('코드에서: 이름으로 manifest 를 찾아 그림을, 없으면 원래 이모지/그림을 그대로(앱이 깨지지 않게).')


def cmd_check(cfg=None):
    """처음 한 번: 무엇이 되고 무엇이 안 되는지 — API 길을 쓸 수 있는지 한 번에."""
    ok = True
    for m in ('PIL', 'numpy'):
        try:
            __import__(m); print(f'[O] {m}')
        except ImportError:
            ok = False; print(f'[X] {m} 없음 — pip install pillow numpy')
    import stitch_fetch as sf
    try:
        sf.api_key(); print('[O] STITCH_API_KEY 있음(값은 찍지 않음)')
    except SystemExit:
        print('[X] STITCH_API_KEY 없음 → 「손 길」(프롬프트를 Stitch 웹에 붙여 넣기). 키 설정은 README')
        return False
    try:
        n = len(sf.Stitch().call('list_projects', {}).get('projects', []))
        print(f'[O] Stitch 연결됨(프로젝트 {n}개) → 「API 길」')
    except BaseException as e:  # sf 는 HTTP 오류에 sys.exit 를 쓴다
        ok = False; print('[X] Stitch 연결 실패:', str(e)[:200])
    if cfg:
        print(f'아직 없는 그림 {len(missing(cfg))}/{len(cfg["items"])}개')
    print('한도: 하루 한도가 있다고 알려짐(풀리는 시각은 확인 못 함 — 2026-12-09 한국 오전 9시 넘어서도 그림 0개). 남은 양은 Stitch 웹 설정 화면에서.')
    return ok


def cmd_add(cfg, sheet, files=None):
    """손 길: Stitch 웹에서 받은 시트 한 장(자홍 바탕)을 아직 없는 그림 순서대로(또는 files 순서로) 잘라 items/ 에 넣는다."""
    import numpy as np
    from PIL import Image
    import assets
    rgb = np.asarray(Image.open(sheet).convert('RGB'))
    boxes = assets.find_boxes(assets.key_out(rgb)[..., 3])
    want = [x for x in cfg['items'] if x['file'] in files] if files else missing(cfg)
    if files:
        want.sort(key=lambda x: files.index(x['file']))
    if len(boxes) != len(want):
        print(f'주의: 찾은 그림 {len(boxes)}개, 넣을 이름 {len(want)}개 — 앞에서부터 짝짓는다. review.png 로 확인', file=sys.stderr)
    im = Image.fromarray(rgb)
    for (x0, y0, x1, y1), x in zip(boxes, want):
        p = 12  # 바탕 조금 남겨 cut 이 바탕색을 다시 잡게
        crop = im.crop((max(0, x0 - p), max(0, y0 - p), min(im.width, x1 + p), min(im.height, y1 + p)))
        os.makedirs(os.path.dirname(item_path(cfg, x)), exist_ok=True)
        crop.save(item_path(cfg, x)); print(x['file'], '<-', (x0, y0, x1, y1))


def selftest():
    import tempfile
    from PIL import Image, ImageDraw
    tmp = tempfile.mkdtemp()
    cfg_path = os.path.join(tmp, 'assets.json')
    items = [{'file': 'apple', 'desc': 'a red apple', 'names': ['사과', '사과 조각']},
             {'file': 'bone', 'desc': 'a big bone', 'names': ['뼈']},
             {'file': 'yarn', 'desc': 'a ball of yarn', 'names': ['실뭉치']}]
    json.dump({'style': 'x', 'raw_dir': 'raw', 'out_dir': 'out', 'size': 64, 'per_sheet': 2, 'items': items}, open(cfg_path, 'w', encoding='utf-8'))
    cfg = load(cfg_path)
    assert list(sheets(cfg)) == ['sheet01', 'sheet02']
    assert 'solid flat magenta' in prompt(cfg, items[:2]) and '2) a big bone.' in prompt(cfg, items[:2])

    def fake(path, color):
        im = Image.new('RGB', (200, 200), (245, 10, 240)); ImageDraw.Draw(im).ellipse((50, 50, 150, 150), fill=color); im.save(path)
    assert len(missing(cfg)) == 3
    d1 = os.path.join(cfg['raw_dir'], 'tries', 't1'); os.makedirs(d1)
    fake(os.path.join(d1, '01_a-big-white-bone.png'), (240, 240, 230))   # 순서가 바뀌어 옴: 뼈가 먼저, 사과는 실패
    assert collect(cfg, items[:2], d1) == 1 and [x['file'] for x in missing(cfg)] == ['apple', 'yarn']
    d2 = os.path.join(cfg['raw_dir'], 'tries', 't2'); os.makedirs(d2)
    fake(os.path.join(d2, '01_a-shiny-red-apple.png'), (220, 30, 30))
    fake(os.path.join(d2, '02_a-big-bone.png'), (10, 10, 10))           # 이미 있는 뼈는 덮지 않음
    assert collect(cfg, items[:2], d2) == 1
    assert Image.open(item_path(cfg, items[1])).getpixel((100, 100))[0] == 240
    d3 = os.path.join(cfg['raw_dir'], 'tries', 't3'); os.makedirs(d3)
    fake(os.path.join(d3, '01_image.png'), (120, 160, 220))              # 설명 없음 → 순서대로
    assert collect(cfg, items[2:], d3) == 1 and not missing(cfg)
    pairs = cmd_match(cfg)
    assert set(pairs) == {'apple', 'bone', 'yarn'}, pairs
    cmd_cut(cfg)
    m = json.load(open(os.path.join(cfg['out_dir'], 'manifest.json'), encoding='utf-8'))
    assert m['사과'] == m['사과 조각'] == 'out/apple.webp' and set(m) == {'사과', '사과 조각', '뼈', '실뭉치'}, m
    im = Image.open(os.path.join(cfg['out_dir'], 'apple.webp'))
    assert im.size == (64, 64) and im.getpixel((0, 0))[3] == 0 and im.getpixel((32, 32))[:3][0] > 180
    # 손 길: 웹에서 받은 시트 한 장 → 빠진 그림 순서대로
    os.remove(item_path(cfg, items[0])); os.remove(item_path(cfg, items[2]))
    sh = Image.new('RGB', (500, 200), (250, 0, 250)); dr = ImageDraw.Draw(sh)
    dr.ellipse((40, 40, 160, 160), fill=(220, 30, 30)); dr.rectangle((320, 50, 440, 150), fill=(120, 160, 220))
    sp = os.path.join(tmp, 'hand.png'); sh.save(sp)
    cmd_add(cfg, sp)
    assert not missing(cfg) and Image.open(item_path(cfg, items[0])).convert('RGB').getpixel((70, 70))[0] == 220
    print('selftest ok')


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(errors='replace')
    if len(sys.argv) < 2 or sys.argv[1] not in ('check', 'plan', 'make', 'add', 'match', 'cut', 'all', 'selftest'):
        sys.exit(__doc__)
    if sys.argv[1] == 'selftest':
        return selftest()
    if sys.argv[1] == 'check':
        return cmd_check(load(sys.argv[2]) if len(sys.argv) > 2 else None)
    cfg = load(sys.argv[2])
    c = sys.argv[1]
    if c == 'add':
        if len(sys.argv) < 4:
            sys.exit('python pipeline.py add design/assets.json 받은시트.png [file1,file2,…]')
        return cmd_add(cfg, sys.argv[3], sys.argv[4].split(',') if len(sys.argv) > 4 else None)
    if c == 'plan': cmd_plan(cfg)
    if c in ('make', 'all'): cmd_make(cfg)
    if c in ('match', 'all'): cmd_match(cfg)
    if c in ('cut', 'all'): cmd_cut(cfg)


if __name__ == '__main__':
    main()
