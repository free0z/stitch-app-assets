# 에셋 계획 — <앱 이름>

> stitch-app-assets 스킬이 쓰고 이어 쓰는 파일. 사람도 직접 고쳐도 된다.

## 설정
- 원본 그림 폴더: `design/stitch/`
- 앱 그림 폴더: `src/assets/` (경로로 쓰는 그림은 `public/`)
- Stitch 프로젝트: (API 길이면 프로젝트 id)

## 화풍
- 이름:
- 고른 까닭:
- 대표 색:
- 공통 꼬리말(모든 프롬프트 끝에):
  ```
  Style: …
  ```

## 에셋 목록
| # | 파일 이름 | 쓰는 곳(파일:줄) | 화면 크기 | 투명 | 시트 | 상태 |
|---|---|---|---|---|---|---|
| 1 |  |  |  |  | A | 제안 |

상태: 제안 → 만듦 → 붙임 → 확인

## 시트
### A — <무엇> (N개, 투명)
```
Generate ONE image only, no app UI, no frame: a sheet of N separate illustrations in one row, evenly spaced, same size. 1) … 2) … Background everywhere outside the illustrations: solid flat magenta (#FF00FF) so it can be cut out. No text, no letters, no numbers, no logos. <공통 꼬리말>
```
받은 파일: `design/stitch/<날짜>_A.png` → `assets.py cut … <이름1>,<이름2> --size …`

## 기록
| 날짜 | 한 일 |
|---|---|
