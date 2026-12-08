# -*- coding: utf-8 -*-
"""Stitch 로 에셋 생성 → 그림 파일로 받기 (MCP 도구가 에이전트에 안 실려 있을 때도 됨 — Stitch MCP 서버에 HTTP 로 직접 요청).

  python stitch_fetch.py --prompt-file sheetA.txt --out design/stitch/2026-12-08_A [--project 123…] [--title "My app assets"]

- 키: 환경변수 STITCH_API_KEY (Windows 는 사용자 환경변수도 읽음). 키는 출력하지 않는다.
- 결과: Stitch 가 그림마다 따로 만든 IMAGE 화면(보통 1024×1024, 자홍 바탕)을 01_<제목>.png … 로,
  전체 배치 화면(DESIGN)은 _layout.png 로 저장. 응답 원본은 _response.json.
- 프로젝트 id 는 처음 한 번 만들고 출력 — asset-plan.md 에 적어 두고 다음엔 --project 로 이어 쓴다.
"""
import argparse, base64, json, os, re, sys, time, urllib.error, urllib.request

URL = 'https://stitch.googleapis.com/mcp'


def api_key():
    k = os.environ.get('STITCH_API_KEY')
    if not k and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h:
                k = winreg.QueryValueEx(h, 'STITCH_API_KEY')[0]
        except OSError:
            pass
    if not k:
        sys.exit('STITCH_API_KEY 가 없습니다 (README 「Stitch API 연결」)')
    return k.strip()


class Stitch:
    def __init__(self):
        self.key, self.sid, self.n = api_key(), None, 0
        self._rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'stitch-app-assets', 'version': '1'}})
        self._rpc('notifications/initialized', notify=True)

    def _rpc(self, method, params=None, notify=False):
        self.n += 1
        body = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
        if not notify:
            body['id'] = self.n
        h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'X-Goog-Api-Key': self.key}
        if self.sid:
            h['Mcp-Session-Id'] = self.sid
        try:
            with urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), h), timeout=900) as r:
                self.sid = r.headers.get('Mcp-Session-Id') or self.sid
                t = r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf-8', 'replace').replace(self.key, '***')
            sys.exit(f'Stitch {e.code}: {msg[:300]}')
        if notify or not t.strip():
            return None
        if not t.lstrip().startswith('{'):  # SSE
            t = [l[5:] for l in t.splitlines() if l.startswith('data:')][-1]
        return json.loads(t)

    def call(self, name, args):
        r = self._rpc('tools/call', {'name': name, 'arguments': args})
        txt = r['result']['content'][0]['text']
        if r['result'].get('isError') or not txt.lstrip().startswith('{'):
            raise RuntimeError(f'{name}: {txt[:300]}')
        return json.loads(txt)


def slug(s, n=40):
    s = re.sub(r'[^0-9A-Za-z]+', '-', s or '').strip('-').lower()
    return s[:n] or 'image'


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(errors='replace')  # Windows 콘솔(cp949)에서 Stitch 답의 특수문자로 멈추지 않게
    ap = argparse.ArgumentParser()
    ap.add_argument('--prompt-file', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--project')
    ap.add_argument('--title', default='app assets')
    ap.add_argument('--device', default='DESKTOP')
    ap.add_argument('--from-response', action='store_true', help='다시 만들지 않고 --out 의 _response.json 에서 그림만 다시 받기')
    a = ap.parse_args()
    st = Stitch()
    if a.from_response:
        g = json.load(open(os.path.join(a.out, '_response.json'), encoding='utf-8'))
        return save_all(st, g, a.out)
    prompt = open(a.prompt_file, encoding='utf-8').read().strip()
    pid = a.project
    if not pid:
        pid = st.call('create_project', {'title': a.title})['name'].split('/')[-1]
        print('project', pid, '(asset-plan.md 에 적어 두세요)')
        time.sleep(5)  # 막 만든 프로젝트에 바로 요청하면 거절될 때가 있음
    try:
        g = st.call('generate_screen_from_text', {'projectId': pid, 'prompt': prompt, 'deviceType': a.device})
    except RuntimeError as e:
        if 'permission' in str(e).lower():
            sys.exit('Stitch 가 거절했습니다(「permission」). 프롬프트가 「앱 화면이 아닌 그림만」을 요구하면 이렇게 됩니다 — '
                     '「An icon gallery screen showing N … on a solid flat magenta (#FF00FF) background」처럼 화면으로 부탁하세요.')
        raise
    os.makedirs(a.out, exist_ok=True)
    open(os.path.join(a.out, '_response.json'), 'w', encoding='utf-8').write(json.dumps(g, ensure_ascii=False, indent=1))
    for oc in g.get('outputComponents', []):
        if oc.get('text'):
            print('Stitch:', oc['text'][:300])
    save_all(st, g, a.out)


def save_all(st, g, out):
    i = 0
    for oc in g.get('outputComponents', []):
        for sc in (oc.get('design') or {}).get('screens', []):
            shot = (sc.get('screenshot') or {}).get('name')
            if not shot:
                continue
            img = st.call('download_file', {'name': shot}).get('image')
            if not img:
                continue
            if sc.get('screenType') == 'IMAGE':
                i += 1
                path = os.path.join(out, f'{i:02d}_{slug(sc.get("title"))}.png')
            else:
                path = os.path.join(out, '_layout.png')
            open(path, 'wb').write(base64.b64decode(img))
            print(sc.get('screenType'), sc.get('width'), sc.get('height'), '->', path)
    if not i:
        # 여러 시트를 한꺼번에 돌리면 답에 IMAGE 가 빠질 때가 있다 → 배치 화면 HTML 의 <img src alt> 에서 받음(alt 는 요청한 순서)
        i = from_layout_html(st, g, out)
    if not i:
        print('따로 받은 그림이 없습니다 — _layout.png 를 assets.py cut 으로 자르세요')
    return i


def from_layout_html(st, g, out):
    n = 0
    for oc in g.get('outputComponents', []):
        for sc in (oc.get('design') or {}).get('screens', []):
            h = (sc.get('htmlCode') or {}).get('name')
            if not h:
                continue
            html = st.call('download_file', {'name': h}).get('html', '')
            for tag in re.findall(r'<img[^>]*>', html):
                src = re.search(r'src="(https://[^"]+)"', tag)
                if not src:
                    continue
                alt = (re.search(r'alt="([^"]*)"', tag) or [None, ''])[1]
                n += 1
                path = os.path.join(out, f'{n:02d}_{slug(alt)}.png')
                with urllib.request.urlopen(src.group(1), timeout=120) as r:
                    data = r.read()
                if not (data[:4] in (bytes([0x89, 80, 78, 71]), b"RIFF") or data[:2] == bytes([0xFF, 0xD8])):  # PNG/WEBP/JPEG 만
                    n -= 1  # 그림이 아니라 로그인 페이지 — 이 그림 주소는 공개가 아님
                    print('받기 실패(로그인 필요):', alt[:40], '— 이 시트는 다시 만드세요')
                    continue
                open(path, 'wb').write(data)
                print('IMG(html)', '->', path)
    return n


if __name__ == '__main__':
    main()
