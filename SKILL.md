---
name: stitch-app-assets
description: 지금 만드는 앱에 들어갈 그림 에셋(앱 아이콘·메뉴 아이콘·캐릭터·빈 화면 그림·배경·카드 그림)을 Google Stitch 로 만들어 붙인다. AI가 앱을 읽고 어울리는 화풍을 제안 → 그림이 필요한 자리를 찾아 에셋 목록 제안 → 사용자가 고르면 Stitch MCP(API)로 만들고 → 정해 둔 폴더에 받고 → 잘라·투명 처리·WebP 로 줄여 → 코드의 자리에 붙인다. Stitch API 가 없으면 Stitch 에 붙여 넣을 프롬프트와 받은 그림을 둘 곳·붙일 자리를 알려 주고, 사용자가 그림을 넣으면 나머지를 한다. "에셋 만들어 줘", "아이콘 만들어 줘", "이모지 대신 그림으로", "앱 그림 넣자", "화풍 정해 줘", "스티치로 그림", "stitch assets", "app icons with Stitch" 같은 말이면 쓴다. 화면(UI) 시안·코드 변환은 이 스킬이 아니라 Stitch 공식 스킬(stitch-generate-design 등)을 쓴다.
---

# Stitch 로 앱 에셋 만들어 붙이기

화면 코드는 이미 있다. 모자란 것은 **그림**이다 — 이모지로 때운 아이콘, 회색 상자로 둔 캐릭터 자리, 비어 있는 첫 화면. 이 스킬은 Stitch 를 그림 공장으로 쓴다: 한 장에 여러 개를 그리게 하고(시트), 받아서 자르고, 제자리에 붙인다.

```
1 화풍 제안 → 2 자리 찾기·에셋 제안 → 3 프롬프트 → 4 만들기(API / 손) → 5 받기 → 6 자르고 붙이기 → 7 확인
```

모든 결정은 `asset-plan.md` 한 파일에 쌓는다(틀: `templates/asset-plan.md`). 다음에 그림을 더 만들 때 같은 화풍·같은 꼬리말로 이어 쓰기 위해서다. 위치는 프로젝트에 디자인 문서 폴더가 있으면 그 안, 없으면 루트의 `design/asset-plan.md`.

필요한 것: Python 3.9+ 와 Pillow·numpy(`pip install pillow numpy`). 처음 한 번 `python <이 스킬>/scripts/assets.py selftest` 로 확인한다.

## 0. 설정 확인 (처음 한 번 — 묻지 말고 찾아서 정한 뒤 한 줄로 알림)

- **원본 그림 폴더**(받은 그대로 보관, 앱 빌드에 안 들어감): 기본 `design/stitch/`.
- **앱 그림 폴더**: 프레임워크로 정한다 — Vite/React 에서 import 하는 그림 `src/assets/`, 경로로 쓰는 그림 `public/`; Next.js `public/`; Flutter `assets/images/`(+ `pubspec.yaml` 등록); 그 밖에는 기존 그림이 있는 폴더.
- **API 길인지 손 길인지**: `python <이 스킬>/scripts/pipeline.py check` — Pillow·numpy·`STITCH_API_KEY`·Stitch 연결을 한 번에 본다. 모두 [O] 면 「API 길」(`pipeline.py` 가 키로 Stitch 에 직접 요청 — 에이전트에 Stitch MCP 도구가 없어도 됨), 키가 없으면 「손 길」(4절). 키 설정은 README. **키 값은 화면에 찍거나 파일에 쓰지 않는다.**
- 이미 `asset-plan.md` 가 있으면 읽고 이어 간다(화풍을 다시 묻지 않음).

## 1. 화풍 제안 (AI 분석 → 사용자가 고름)

앱을 읽는다: README·앱 이름·대상(어린이/직장인/전문가)·주제, 색(CSS 변수·Tailwind 설정·테마 파일), 글꼴, 이미 있는 그림. 그리고 **후보 3개**를 낸다. 후보마다:

- 이름 한 줄 + 왜 이 앱에 맞는지 한 줄(대상·주제·지금 색과 어떻게 어울리나)
- 영어 **공통 꼬리말**(모든 프롬프트 끝에 붙여 화풍을 고정하는 문장) — 예: `Style: flat risograph print, 4 inks (teal, coral, mustard, navy), visible grain, thick rounded shapes, no gradients, no text.`
- 추천 하나에 ★.

예시 화풍 갈래(그대로 쓰지 말고 앱에 맞게): 리소그래프 인쇄, 3D 클레이, 종이 오림, 크레파스 그림책, 플랫 벡터, 아이소메트릭 미니어처, 픽셀 아트, 수채 스케치, 글래스(반투명) 아이콘. **남의 캐릭터·브랜드 화풍을 이름으로 부르지 않는다**(「○○ 스타일」 금지 — 특징을 말로 풀어 쓴다).

사용자가 고르면 `asset-plan.md` 「화풍」에 이름·꼬리말·대표 색을 적는다.

**앱에 이미 그림(캐릭터·삽화)이 있으면 후보를 내지 않고 그 화풍에 맞춘다** — 그림 몇 장을 보고 꼬리말을 그 특징(선 굵기·색·질감·테두리)으로 쓰고, 한 줄로 알린다. 새 아이콘이 기존 그림과 따로 놀면 오히려 나빠진다(2026-12-09 다른 선생님 앱 80개 아이콘에서 확인).

## 2. 그림이 필요한 자리 찾기 → 에셋 목록 제안

코드에서 찾는다(사용자에게 묻지 않음):

- 아이콘 대신 쓴 **이모지**(`grep -nP "[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]"` 를 화면 파일에), 글자 아이콘
- **자리표시 그림**: `placeholder`, `TODO`·`FIXME` 중 그림 이야기, 회색 상자, `via.placeholder.com`·`picsum` 주소
- **없는 파일을 가리키는 그림 경로**(`<img src`, `import … .png|.webp|.svg`, `url(`)
- 그림이 있으면 좋은 고정 자리: 앱 아이콘·파비콘·`og:image`, 첫 화면(히어로), **빈 화면**(목록이 비었을 때), 로그인·온보딩, 404, 안내 캐릭터
- 아이콘 세트가 이미 있는 라이브러리(lucide 등)로 충분한 작은 UI 아이콘은 **바꾸자고 하지 않는다** — 그림이 화면을 더 낫게 만드는 곳만.

결과를 표로 보여 주고 고르게 한다(전부/일부/더하기):

| # | 파일 이름 | 쓰는 곳(파일:줄) | 화면 크기 | 투명 | 시트 |
|---|---|---|---|---|---|
| 1 | `icon-home` | `src/Nav.tsx:12` (🏠) | 48px | O | A |

크기·투명이 같은 것끼리 **시트 하나로 묶는다**(한 장에 3~6개). 시트 하나 = 프롬프트 하나 = 생성 한 번 → 화풍이 고르고 API 도 아낀다. 큰 배경·장면은 한 장에 하나.

## 3. 프롬프트 쓰기

`asset-plan.md` 「시트」에 시트마다 프롬프트를 적는다. 영어로. **Stitch 는 화면(UI) 도구라 「앱 화면 말고 그림만」이라고 하면 `The caller does not have permission` 으로 거절한다 — 늘 「갤러리 화면」으로 부탁한다**(2026-12 확인):

- **아이콘·스티커·캐릭터(투명으로 쓸 것)**:
  `An icon gallery screen showing N large illustrated icons in a grid on a solid flat magenta (#FF00FF) background: 1) … 2) … 3) … No text.` + 공통 꼬리말
  → Stitch 는 그림마다 **따로 1024×1024 그림(IMAGE)** 을 만들고, 그것을 늘어놓은 화면(DESIGN)을 하나 더 준다. 그림 하나씩 받으니 시트를 자를 일이 거의 없다.
- **칸 모양 그대로 쓸 아이콘(앱 타일)**: `each inside its own rounded-square cream tile` 를 더하고 자르기에서 `--keep-tile`.
- **배경·장면**: `A full-screen illustration screen: 16:9 landscape illustration of …, no text, no UI elements.` + 꼬리말. 자홍 없음.

규칙: 자홍(#FF00FF)은 그림 안 색으로 쓰지 않는다(분홍·보라 물건은 `deep purple`·`soft pink` 로 — 자르기가 먹어 버린다). 글자·숫자·로고·실존 브랜드·남의 캐릭터 금지.

## 4. 만들기

### API 길 (Stitch 키 있음) — `pipeline.py` 하나로

2절 에셋 표를 `design/assets.json` 으로 옮긴다(틀: `templates/assets.json` — `items` 마다 `file`·영어 `desc`·앱에서 쓰는 `names`). 그다음:

```
python <이 스킬>/scripts/pipeline.py plan  design/assets.json   # 시트 나누기·프롬프트 확인(만들지 않음)
python <이 스킬>/scripts/pipeline.py all   design/assets.json   # 만들기 → 짝 맞추기 → 오리기 → manifest.json
```

- `make`: **아직 없는 그림만** 시트로 묶어 **동시에 3장씩**(`parallel`) 만든다. 받은 그림은 바로 짝을 지어 `raw_dir/items/<file>.png` 로 모이고 덮어쓰지 않는다 — 다시 돌리면 빠진 그림만 새 시트로(이어 하기). 시도마다 `raw_dir/tries/<시각>_sheetNN/` 에 응답 원본, `raw_dir/_log.jsonl` 에 한 줄(시각·요청·받음·걸린 초 — 한도를 재는 자료). 처음엔 Stitch 프로젝트를 만들어 `assets.json` 에 적는다.
- `match`: `items/` 를 모아 **`raw_dir/review.png`** 를 만든다 — **반드시 눈으로 본다**(짝은 그림 제목 낱말로 맞춘다. Stitch 는 순서를 바꿔 보내기도 함). 틀린 그림은 `items/<file>.png` 를 지우고(또는 바꿔 넣고) 다시 `make`/`cut`.
- `cut`: 바탕을 빼고 `out_dir` 에 `<file>.webp`(`size`)와 **`manifest.json`({앱 이름: 그림 경로})**. 코드는 이름으로 manifest 를 찾아 그림을, 없으면 원래 이모지를 그대로 쓰게 붙인다 — 실패한 시트가 있어도 앱이 깨지지 않는다.
- 한 장씩 손으로 할 때는 `stitch_fetch.py --prompt-file … --out …` 와 `assets.py cut …` 를 따로 써도 된다.
- 에이전트에 Stitch MCP 도구가 실려 있으면 도구로 해도 된다: `generate_screen_from_text` → 답의 `outputComponents[].design.screens[]` 에서 `screenType: IMAGE` 인 것의 `screenshot.name` 을 `download_file` → base64 `image` 를 PNG 로. `downloadUrl` 을 curl 로 직접 받지 않는다(인증 JSON 이 온다).
- **순서는 믿지 않는다.** 동시에 돌리면 답에 IMAGE 가 빠질 때가 있는데, 스크립트가 배치 화면 HTML 의 `<img alt>`(요청한 순서)에서 대신 받는다.
- 시트 한 장에 1~1.5분, 동시 3장이면 8장에 1.5분쯤(2026-12-09).
- **한도**: Stitch 는 무료에 하루 한도가 있다고 알려져 있다(Google 포럼 답변·안내 글에는 매일 GMT 자정에 풀린다고 하나 숫자는 글마다 다름). **실제로는 풀리는 시각을 확인하지 못했다** — 하루 80장쯤 만든 다음 날 한국 오전 9시 2분에 다시 해도 9개 중 0개(2026-12-09). 그림 생성에 따로 한도가 있을 수 있다. 남은 양은 Stitch 웹 설정 화면. 한도에 닿으면 **Stitch 는 오류 없이 「만들었다」고 답하고**, 배치 화면에는 깨진 그림만, 그림 주소는 로그인 페이지로 간다 — 스크립트가 걸러 「아직 없음」으로 남긴다. 바로 다시 돌리지 않는다(한 장씩 차례로 해도 똑같다). 한도가 풀린 뒤 `make` 를 다시 — 빠진 것만 만든다. 그림이 많으면 하루에 다 하려 하지 말고 화면에서 중요한 자리부터.
- 「No text」라고 해도 봉지·상자 같은 물건엔 글자(「CRUNCH」 등)를 그려 넣을 때가 있다 — review.png 에서 본다.
- 거절(`permission`)이 나면 프롬프트가 「화면」이 아닌 것 — 3절 꼴로(`pipeline.py` 는 늘 그 꼴로 쓴다).

### 손 길 (API 없음 — 여기까지는 늘 해 준다)

사용자에게 **한 번에** 준다:

1. 열 곳: https://stitch.withgoogle.com
2. 시트별로 붙여 넣을 프롬프트(코드 블록, 복사하기 좋게) — `pipeline.py plan design/assets.json` 이 뽑아 준다
3. 받은 그림을 둘 곳과 파일 이름: `design/stitch/<날짜>_<시트>.png` (Stitch 화면을 통째로 받아도 된다 — 자홍 바탕이면 잘린다)
4. 각 그림이 붙을 자리(2절 표의 「쓰는 곳」)
5. 「다 넣었으면 '받은 그림 붙여 줘'라고 말해 주세요」

사용자가 넣으면: `pipeline.py add design/assets.json design/stitch/<시트>.png` (빠진 그림 순서대로 — 위→아래, 왼→오. 순서가 다르면 끝에 `file1,file2,…`) → `match` 로 review.png 확인 → `cut`. 그다음은 API 길과 같다. 그림 하나씩 받았으면 `raw_dir/items/<file>.png` 이름으로 넣어도 된다.

## 5–6. 자르고 붙이기

```
python <이 스킬>/scripts/assets.py cut   <시트.png> <앱 그림 폴더> icon-home,icon-search,- --size 128
python <이 스킬>/scripts/assets.py shrink <배경.png> <앱 그림 폴더>/bg-home.webp --max 1440
```

- 그림 하나짜리(IMAGE)도 같은 `cut` 으로 — 이름 하나만 준다: `assets.py cut design/stitch/…/01_….png src/assets icon-home --size 128`. 자홍 바탕에 진 그림자는 반투명 검은 그림자로 바뀐다.
- 칸 순서는 위→아래, 왼→오. 개수가 안 맞으면 경고가 나온다 — 받은 그림을 보고 이름 순서를 맞춘다(`-` = 건너뜀).
- **크기**: 화면 크기의 2배(레티나). 48px 아이콘 → `--size 96`, 카드 그림 → 256~320, 배경 → `--max 1440`. 앱 아이콘·파비콘은 플랫폼이 정한 크기(512·192·32 …)를 PNG 로 따로 만든다.
- 형식은 WebP(투명 유지). 원본 PNG 는 원본 폴더에만 두고 앱 폴더에 넣지 않는다.
- **코드에 붙인다**: 2절 표의 자리마다 이모지·자리표시를 그림으로 바꾼다. `alt`(꾸밈이면 `alt=""`), `width/height`(자리 흔들림 방지), 다크 모드가 있으면 어두운 바탕에서도 보이는지. 이모지 하나를 그림으로 바꿀 때 글자 크기·줄 맞춤이 그대로인지 본다.
- **manifest 로 붙이는 꼴** — 화면 곳곳의 이모지를 하나씩 고치지 말고, 그림을 그리는 함수 하나에서 「이름 → 그림, 없으면 이모지」로 바꾼다(그림이 덜 만들어져도 앱이 깨지지 않음):

  ```tsx
  // React(Vite): out_dir = src/assets/icons
  import manifest from './assets/icons/manifest.json'
  const FILES = import.meta.glob('./assets/icons/*.webp', { eager: true, import: 'default' }) as Record<string, string>
  export function Icon({ name, emoji, size = 24 }: { name: string; emoji: string; size?: number }) {
    const f = (manifest as Record<string, string>)[name]?.split('/').pop()
    const src = f && FILES[`./assets/icons/${f}`]
    return src ? <img src={src} alt="" width={size} height={size} /> : <span aria-hidden>{emoji}</span>
  }
  ```
  HTML 한 파일 앱(빌드 없음)은 WebP 를 data URL 로 바꿔 `<script>` 안 `{이름: 'data:image/webp;base64,…'}` 표 하나로 넣고, 이모지를 찍는 함수(보통 `innerHTML` 을 만드는 곳 몇 군데)만 그 표를 먼저 보게 고친다. 원본 HTML 은 두고 새 파일로.
- 프로젝트에 저작권·출처 목록(CREDITS, NOTICE, 라이선스 화면)이 있으면 한 줄: `Illustrations generated with Google Stitch (<날짜>)`. AI 로 만든 그림이라는 사실은 숨기지 않는다. 생성물 이용 조건은 사용자가 Google 약관을 확인하게 알린다.

## 7. 확인 (빠뜨리면 끝난 게 아니다)

- 앱을 빌드·실행해 바뀐 화면을 **실제로 열어** 본다: 그림 깨짐, 남은 자홍 테두리(분홍 실선), 잘린 칸, 늘어진 비율, 다크 모드.
- 보고: 만든 에셋 표(채움/남음), 원본 위치, 바뀐 코드 자리, 확인한 화면, 다음에 만들 것. `asset-plan.md` 표의 상태 칸을 갱신.
- 커밋·배포는 사용자가 말할 때만.
