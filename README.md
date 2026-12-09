# 🎨 stitch-app-assets

> **앱은 다 만들었는데 그림이 이모지뿐이라면** — AI가 화풍을 골라 주고, Google Stitch 로 그림을 만들어 잘라서 제자리에 붙여 주는 스킬입니다.

바이브 코딩으로 앱을 만들면 기능은 금방 되는데, 그림은 늘 이모지나 회색 상자로 남습니다. 이 스킬을 넣고 **「이 앱 에셋 만들어 줘」** 라고 하면:

1. AI가 앱을 읽고 **어울리는 화풍 3개**를 제안합니다
2. 코드에서 **그림이 필요한 자리**(이모지 아이콘·빈 화면·캐릭터 자리)를 찾아 목록으로 보여 줍니다
3. Stitch 에 넣을 **프롬프트**를 씁니다 — 한 장에 여러 그림을 그리게 해서 화풍이 고르게 맞습니다
4. 받은 그림을 **잘라서 배경을 투명하게, 가볍게 줄여** 코드의 제자리에 붙입니다

**✅ Stitch API 가 없어도 됩니다.** 프롬프트를 [Stitch](https://stitch.withgoogle.com) 에 붙여 넣고 그림만 받아 오면, 자르고 붙이는 일은 AI가 합니다. API 키를 연결하면 그 과정까지 맡깁니다.

Claude Code · Codex · Gemini 에서 씁니다. 무료(MIT).

![Stitch 가 만든 그림(위) → 자홍을 빼고 그림자를 살려 오린 결과(아래, 밝은·어두운 바탕)](docs/example.webp)

---

```
"이 앱 에셋 만들어 줘"
 → AI 가 앱을 읽고 어울리는 화풍 3개 제안 (고르기)
 → 그림이 필요한 자리를 코드에서 찾아 에셋 목록 제안 (고르기)
 → Stitch API 로 한 장에 여러 개씩 생성 → 정해 둔 폴더에 받기
 → 자홍 바탕을 투명으로, 칸마다 자르기, WebP 로 줄이기
 → 코드의 이모지·자리표시를 그림으로 바꾸고 화면 확인
```

Stitch API 가 없어도 됩니다. 그때는 Stitch 에 붙여 넣을 프롬프트, 받은 그림을 둘 곳, 붙일 자리까지 알려 주고, 그림을 넣으면 나머지(자르기·붙이기)를 합니다.

화면(UI) 시안·디자인을 코드로 바꾸는 일은 Google 공식 [stitch-skills](https://github.com/google-labs-code/stitch-skills) 를 쓰세요. 이 스킬은 **그림 에셋**만 다룹니다.

## 설치

Agent Skills 형식(`SKILL.md`)을 읽는 에이전트면 됩니다.

| 에이전트 | 넣을 곳 |
|---|---|
| Claude Code | `~/.claude/skills/stitch-app-assets/` (프로젝트 전용이면 `.claude/skills/…`) |
| Codex | `~/.codex/skills/stitch-app-assets/` |
| Gemini CLI / Antigravity | `~/.gemini/skills/stitch-app-assets/` 또는 프로젝트 `.agents/skills/…` |

```bash
git clone https://github.com/free0z/stitch-app-assets ~/.claude/skills/stitch-app-assets
pip install pillow numpy
python ~/.claude/skills/stitch-app-assets/scripts/assets.py selftest   # → selftest ok
```

## Stitch API 연결 (선택)

1. https://stitch.withgoogle.com → 설정(Settings) → API Keys 에서 키 만들기
2. 키를 환경변수 `STITCH_API_KEY` 에 넣기 — **채팅창에 붙여 넣지 마세요.**
   - Windows: 시작 메뉴에서 「계정의 환경 변수 편집」 → 사용자 변수 「새로 만들기」 → 이름 `STITCH_API_KEY`, 값에 키 붙여 넣기 → 확인. (PowerShell `Read-Host` 로 붙여 넣으면 키 일부만 들어간 일이 있었습니다.)
   - macOS/Linux: `~/.zshrc` 등에 `export STITCH_API_KEY=…`
3. 확인: `python scripts/pipeline.py check` → 모두 [O] 면 끝. 스크립트(`pipeline.py`·`stitch_fetch.py`)는 키로 Stitch 에 직접 요청하므로 아래 MCP 등록은 **없어도 됩니다.**
4. (선택) 에이전트가 Stitch 도구를 직접 쓰게 하려면 MCP 서버 등록 (Claude Code 예):
   ```bash
   claude mcp add-json stitch '{"type":"http","url":"https://stitch.googleapis.com/mcp","headers":{"X-Goog-Api-Key":"${STITCH_API_KEY}"}}' --scope user
   ```
   다른 에이전트는 같은 주소·헤더로 HTTP MCP 서버를 등록합니다.
   에이전트를 다시 열고 `claude mcp list` 에서 `stitch … Connected` 확인.
5. 한도: Stitch 는 무료이고 하루 한도가 있습니다(언제 풀리는지는 확인 못 함 — 남은 양은 Stitch 설정 화면). 한도에 닿으면 오류 없이 빈 그림이 옵니다 — 시간을 두고 `pipeline.py make` 를 다시 돌리면 빠진 것만 만듭니다. 한 번에 수십 장을 만들 계획이면 며칠로 나누세요.

## 쓰는 말

- "이 앱 에셋 만들어 줘" / "아이콘을 이모지 말고 그림으로"
- "화풍부터 정해 줘"
- "빈 화면 그림이랑 캐릭터만 만들어 줘"
- (손 길) "받은 그림 붙여 줘"

결정은 프로젝트의 `design/asset-plan.md` 한 파일에 쌓입니다(화풍·공통 꼬리말·에셋 표·시트 프롬프트). 다음에 그림을 더할 때 같은 화풍으로 이어집니다.

## 스크립트만 쓰기

```bash
python scripts/pipeline.py check                    # 키·연결 확인
python scripts/pipeline.py all design/assets.json   # 에셋 표 하나로 만들기→짝 맞추기→오리기→manifest.json (틀: templates/assets.json)
python scripts/pipeline.py add design/assets.json sheet.png   # 키 없이: Stitch 웹에서 받은 시트를 빠진 그림 순서대로 넣기
```

```bash
python scripts/stitch_fetch.py --prompt-file sheet.txt --out design/stitch/2026-12-08_A   # Stitch 로 만들고 받기(키 필요)
```

자르기는 Stitch 가 아닌 다른 그림 AI 로 만든 시트에도 됩니다 — 바탕만 자홍(#FF00FF)이면.

```bash
python scripts/assets.py cut sheet.png src/assets icon-home,icon-search,-,icon-gear --size 128
python scripts/assets.py cut tiles.png public/icons a,b,c --size 192 --keep-tile --fill F1ECE2
python scripts/assets.py shrink hero.png public/hero.webp --max 1440
```

## 왜 자홍 바탕인가

그림 AI 는 투명 PNG 를 잘 못 만듭니다. 그림에 거의 안 쓰는 색(자홍 #FF00FF)을 바탕으로 깔게 하고, 받은 뒤 그 색과 가장자리 분홍 번짐을 투명으로 바꾸면 깔끔하게 떨어집니다. 한 장에 여러 개를 그리게 하면 화풍이 고르게 맞고 생성 횟수도 줄어듭니다.

## 알아 둘 것

- Stitch 는 화면 디자인 도구라, 「앱 화면 말고 그림만」이라고 하면 거절합니다(`The caller does not have permission`). 그래서 스킬은 늘 「아이콘 갤러리 화면」으로 부탁합니다. 그러면 Stitch 가 그림마다 따로 1024px 그림을 만들어 줍니다.
- MCP 도구가 에이전트에 안 실려 있어도 `scripts/stitch_fetch.py` 가 같은 서버에 직접 요청해 그림을 받습니다.
- 생성물 이용 조건은 Google 약관을 따릅니다. AI 로 만든 그림이라는 사실은 밝히기를 권합니다.
- 남의 캐릭터·브랜드 화풍을 흉내 내는 프롬프트는 쓰지 않습니다.

## 만든 곳

초등 교사가 수업 앱을 만들며 쓰던 방식([하온랩](https://haonlab.kr))을 누구나 쓰게 정리했습니다. MIT License.

---

### English (short)

An agent skill that turns Google Stitch into an asset factory for an existing app: it analyzes the app and proposes 3 art styles, finds where images are missing (emoji icons, placeholders, empty states), generates sprite sheets on a magenta background through the Stitch MCP, cuts them into transparent WebP files, and wires them into your code. Without a Stitch API key it gives you ready-to-paste prompts, file names and target locations, then does the cutting and wiring. Requires Python 3.9+, Pillow and numpy. MIT.
