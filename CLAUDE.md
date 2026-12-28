# 학점 앱 저장소

**이 저장소는 공개입니다. 원본을 절대 커밋하지 마세요.**

- `index.html` 은 비밀번호로 잠근 파일입니다. 직접 고치지 말고 `tools/lock.py` 로 만듭니다.
- `sw.js` 와 `hakjeom.ics` 에도 과목명·학교·일정 제목을 넣지 않습니다. 알림용 일정은 잠금을 푼 기기 안(IndexedDB)에만 있습니다.
- 커밋 제목과 본문에도 과목, 학교, 학점, 시험 계획을 적지 않습니다. `v2.21 업데이트` 처럼만 씁니다.
- 비밀번호는 사용자에게 묻고, 파일이나 커밋에 적지 않습니다.

## 고치는 순서

1. `python tools/lock.py unlock <저장소 밖 빈 폴더>` 로 원본을 꺼냅니다.
2. 그 폴더의 `index.html`, `일정.json`, `hakjeom.ics` 를 고칩니다.
3. `python tools/lock.py lock <그 폴더>` 로 잠급니다. 새는 글귀가 있으면 스스로 멈춥니다.
4. 바뀐 `index.html`, `sw.js`, `hakjeom.ics` 를 커밋합니다.

PC 의 생성 스크립트가 만든 결과(원본 `index.html`, `sw.js`, `hakjeom.ics`)를 저장소에 바로 복사하지 말고, 저장소 밖 폴더에 두고 3번부터 하세요.
