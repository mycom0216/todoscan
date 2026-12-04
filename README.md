# TodoScan

코드 TODO/FIXME 부채 집계기. `TODO(작성자, 2026-01-15): 내용 #123` 형식을 파싱해 오래된 항목, 이슈 번호 없는 항목, 작성자 없는 항목을 찾아 집계합니다. Python 표준 라이브러리만 사용합니다.

## 실행
```bash
cd todoscan
set PYTHONPATH=src            # PowerShell: $env:PYTHONPATH="src"
python -m todoscan scan samples/code --today 2026-12-02 --exclude vendor/
python -m todoscan scan samples/code --today 2026-12-02 --format json --fail-on high
python -m unittest discover -s tests
```

| 옵션 | 설명 |
|---|---|
| `--today YYYY-MM-DD` | 기준일 (기본: 오늘). 고정하면 결과가 재현됩니다 |
| `--stale-days N` | 오래됨 기준 일수 (기본 90) |
| `--format md\|json` | 출력 형식 (기본 md) |
| `--fail-on low\|medium\|high` | 해당 심각도 이상이 있으면 종료 코드 1 |
| `--exclude 패턴` | 반복 가능. `vendor/`는 디렉터리, `*.min.js`는 이름 |

종료 코드: 0 정상, 1 `--fail-on` 기준 이상 발견, 2 입력 오류. 심볼릭 링크와 정규 파일이 아닌 항목은 읽지 않습니다. 기본 제외: `.git/` `node_modules/` `__pycache__/`

## 규칙
| ID | 내용 | 심각도 |
|---|---|---|
| TS001 | 기준일수를 넘은 오래된 항목 | FIXME·HACK HIGH, TODO·XXX MEDIUM |
| TS002 | 이슈 번호 없음 | LOW |
| TS003 | 작성자 없음 | LOW |
| TS004 | 날짜 없음 | LOW |
| TS005 | 날짜 형식 오류 | LOW |

## 구조
```
src/todoscan/   parser · rules · scanner · report · cli
samples/code/   가짜 샘플 코드 (py, js, java, go, sql, vendor/, notes.txt)
tests/          unittest 34개
docs/           요구사항 분석서·명세서, 개발일정표, 포트폴리오, 순서도, 데이터 정의서
```

## 한계
정규식 기반이라 여러 줄 문자열이나 Python 삼중 따옴표 안의 `#`을 주석으로 오인할 수 있고, 주석 중간의 태그(`# 참고: TODO`)와 소문자 태그는 찾지 못합니다. 자세한 내용은 [포트폴리오](docs/04_포트폴리오.md)와 [데이터 정의서](docs/06_데이터정의서.md)를 참고하세요.

## 문서
- [01 요구사항 분석서](docs/01_요구사항분석서.md)
- [02 요구사항 명세서](docs/02_요구사항명세서.md)
- [03 개발일정표](docs/03_개발일정표.md)
- [04 포트폴리오](docs/04_포트폴리오.md)
- [05 순서도](docs/05_순서도.md)
- [06 데이터 정의서](docs/06_데이터정의서.md)
