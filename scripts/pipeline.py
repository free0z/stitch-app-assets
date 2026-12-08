# -*- coding: utf-8 -*-
"""에셋 표 한 파일(assets.json)로 Stitch 생성 → 받기 → 이름 맞추기 → 오리기 → 붙일 목록(manifest)까지.

  python pipeline.py plan  design/assets.json      시트로 나누고 프롬프트를 보여 줌(만들지 않음)
  python pipeline.py make  design/assets.json      시트를 Stitch 로 만들고 받음(이미 받은 시트는 건너뜀 — 이어 하기)
  python pipeline.py match design/assets.json      받은 그림 ↔ 항목 짝 + 눈으로 볼 review.png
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
  그림이 안 나오는 시트가 생긴다 → 상태 파일에 failed 로 남고, 시간을 두고 make 를 다시 돌리면 그 시트만 다시 만든다.
"""
import glob
import json
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STOP = set('a an the of with and for small single cute pastel in on icon soft clay style hand drawn sticker few one'.split())


def words(t):
    return {w for w in re.findall(r'[a-z]+', (t or '').lower()) if w not in STOP and len(w) > 2}


def load(path):
    cfg = json.load(open(path, encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(path))
    for k in ('raw_dir', 'out_dir'):
        cfg[k] = os.path.normpath(os.path.join(base, cfg[k]))
    cfg.setdefault('size', 128); cfg.setdefault('per_sheet', 6); cfg.setdefault('parallel', 3)
    cfg['_path'] = path
    cfg['_state'] = os.path.join(cfg['raw_dir'], '_state.json')
    return cfg


def sheets(cfg):
    it, n = cfg['items'], cfg['per_sheet']
    return {f'sheet{k // n + 1:02d}': it[k:k + n] for k in range(0, len(it), n)}


def prompt(cfg, items):
    body = ' '.join(f'{i + 1}) {x["desc"]}.' for i, x in enumerate(items))
    return (f'An icon gallery screen showing {len(items)} large illustrated icons in a grid on a solid flat magenta (#FF00FF) '
            f'background: {body} No text. {cfg.get("style", "")}').strip()


def state(cfg):
    return json.load(open(cfg['_state'], encoding='utf-8')) if os.path.exists(cfg['_state']) else {}


def save_state(cfg, st):
    os.makedirs(cfg['raw_dir'], exist_ok=True)
    json.dump(st, open(cfg['_state'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def cmd_plan(cfg):
    for name, items in sheets(cfg).items():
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
    stt = state(cfg)
    todo = [(n, it) for n, it in sheets(cfg).items() if stt.get(n, {}).get('status') != 'ok']
    print(f'만들 시트 {len(todo)}장 (동시에 {cfg["parallel"]}장씩)')
    lock, gate = threading.Lock(), threading.Semaphore(cfg['parallel'])

    def run(name, items):
        with gate:
            out = os.path.join(cfg['raw_dir'], name)
            os.makedirs(out, exist_ok=True)
            got, err = 0, ''
            try:
                s = sf.Stitch()
                g = s.call('generate_screen_from_text', {'projectId': cfg['project'], 'prompt': prompt(cfg, items), 'deviceType': 'DESKTOP'})
                json.dump(g, open(os.path.join(out, '_response.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                for f in glob.glob(os.path.join(out, '0*.png')):
                    os.remove(f)  # 지난번 실패한 받기 찌꺼기(이 스크립트가 만든 것)
                got = sf.save_all(s, g, out)
            except Exception as e:  # 시트 하나가 실패해도 나머지는 계속
                err = str(e)[:200]
            ok = got >= len(items)
            with lock:
                stt[name] = {'status': 'ok' if ok else 'failed', 'got': got, 'want': len(items), 'error': err, 'at': time.strftime('%Y-%m-%d %H:%M')}
                save_state(cfg, stt)
            print(f'[{name}] {"ok" if ok else "실패"} {got}/{len(items)} {err}')

    ts = [threading.Thread(target=run, args=t) for t in todo]
    for t in ts: t.start()
    for t in ts: t.join()
    bad = [n for n, v in stt.items() if v['status'] != 'ok']
    if bad:
        print('실패한 시트:', ', '.join(bad), '— 시간을 두고 make 를 다시 돌리면 이 시트만 다시 만든다. 그동안 그 자리는 원래 그림/이모지로 둔다.')


def cmd_match(cfg):
    from PIL import Image, ImageDraw
    pairs = {}
    for name, items in sheets(cfg).items():
        d = os.path.join(cfg['raw_dir'], name)
        fs = sorted(glob.glob(os.path.join(d, '0*.png')))
        if not fs:
            continue
        titles = [os.path.basename(f)[3:-4].replace('-', ' ') for f in fs]
        r = os.path.join(d, '_response.json')
        if os.path.exists(r):
            g = json.load(open(r, encoding='utf-8'))
            full = [s.get('title', '') for oc in g.get('outputComponents', []) for s in (oc.get('design') or {}).get('screens', []) if s.get('screenType') == 'IMAGE']
            if len(full) == len(fs):
                titles = full
        if all(not words(t) for t in titles):  # 설명 없음 = 요청한 순서(배치 화면 HTML 에서 받은 것)
            for k, x in enumerate(items[:len(fs)]):
                pairs[x['file']] = fs[k]
            continue
        used = set()
        for x in items:  # 설명 낱말이 가장 많이 겹치는 그림(Stitch 는 순서를 바꿔 보낼 때가 있음)
            best = max(((len(words(x['desc']) & words(t)), j) for j, t in enumerate(titles) if j not in used), default=(0, None))
            if best[1] is not None:
                used.add(best[1]); pairs[x['file']] = fs[best[1]]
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
    mf = os.path.join(cfg['out_dir'], 'manifest.json')
    json.dump(manifest, open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    names = [n for x in cfg['items'] for n in (x.get('names') or [x['file']])]
    print(f'오림 {len(set(manifest.values()))}장, 이름 {len(manifest)}/{len(names)} → {mf}')
    print('코드에서: 이름으로 manifest 를 찾아 그림을, 없으면 원래 이모지/그림을 그대로(앱이 깨지지 않게).')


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
    d1 = os.path.join(cfg['raw_dir'], 'sheet01'); os.makedirs(d1)
    fake(os.path.join(d1, '01_a-big-white-bone.png'), (240, 240, 230))   # 순서가 바뀌어 옴: 뼈가 먼저
    fake(os.path.join(d1, '02_a-shiny-red-apple.png'), (220, 30, 30))
    d2 = os.path.join(cfg['raw_dir'], 'sheet02'); os.makedirs(d2)
    fake(os.path.join(d2, '01_image.png'), (120, 160, 220))              # 설명 없음 → 순서대로
    pairs = cmd_match(cfg)
    assert pairs['apple'].endswith('02_a-shiny-red-apple.png') and pairs['bone'].endswith('01_a-big-white-bone.png'), pairs
    assert pairs['yarn'].endswith('01_image.png')
    cmd_cut(cfg)
    m = json.load(open(os.path.join(cfg['out_dir'], 'manifest.json'), encoding='utf-8'))
    assert m['사과'] == m['사과 조각'] == 'out/apple.webp' and set(m) == {'사과', '사과 조각', '뼈', '실뭉치'}, m
    im = Image.open(os.path.join(cfg['out_dir'], 'apple.webp'))
    assert im.size == (64, 64) and im.getpixel((0, 0))[3] == 0 and im.getpixel((32, 32))[:3][0] > 180
    print('selftest ok')


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(errors='replace')
    if len(sys.argv) < 2 or sys.argv[1] not in ('plan', 'make', 'match', 'cut', 'all', 'selftest'):
        sys.exit(__doc__)
    if sys.argv[1] == 'selftest':
        return selftest()
    cfg = load(sys.argv[2])
    c = sys.argv[1]
    if c == 'plan': cmd_plan(cfg)
    if c in ('make', 'all'): cmd_make(cfg)
    if c in ('match', 'all'): cmd_match(cfg)
    if c in ('cut', 'all'): cmd_cut(cfg)


if __name__ == '__main__':
    main()
