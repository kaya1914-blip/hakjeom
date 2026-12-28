"""학점 앱 잠금 도구. 이 저장소는 공개라서 원본을 올리지 않고 잠근 파일만 올립니다.

  python tools/lock.py unlock <원본폴더>   잠긴 내용을 풀어 원본을 꺼냄
  python tools/lock.py lock   <원본폴더>   원본을 잠가 배포 파일을 만듦
      --new-password                       비밀번호를 바꿀 때만

원본폴더는 저장소 밖이어야 합니다. 들어 있는 것: index.html, 일정.json(알림용), hakjeom.ics
일정.json 이 없으면 원본 sw.js 의 `const 일정 = [...]` 을 읽습니다.
비밀번호는 물어보거나 환경변수 HAKJEOM_PW 로 받습니다. 파일이나 커밋에 적지 마세요.
필요한 것: pip install cryptography
"""
import base64, getpass, hashlib, json, os, re, sys, unicodedata
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REPO = Path(__file__).resolve().parent.parent
ITER = 600_000
# 공개 파일에 있어도 되는 글귀 (앱 이름과 안내 문구). 과목·학교·시험 이름은 넣지 마세요.
PUBLIC_OK = {"학점은행", "일정 있음", "앱에서 확인", "이 기기에서 기억하기"}
b64 = lambda b: base64.b64encode(b).decode()


def key(pw, salt, iters):
    pw = unicodedata.normalize("NFC", pw.strip()).encode()
    return hashlib.pbkdf2_hmac("sha256", pw, salt, iters, 32)


def current():
    """지금 저장소의 잠긴 내용 (salt, iv, 반복횟수, 암호문). 잠겨 있지 않으면 None"""
    p = REPO / "index.html"
    m = p.exists() and re.search(r'<script id="ct"[^>]*data-salt="([^"]+)" data-iv="([^"]+)" data-iter="(\d+)">([^<]+)<',
                                 p.read_text("utf-8"))
    return m and (base64.b64decode(m[1]), base64.b64decode(m[2]), int(m[3]), base64.b64decode(m[4]))


def decrypt(pw):
    if not current():
        sys.exit("저장소의 index.html 이 잠긴 파일이 아닙니다.")
    salt, iv, iters, ct = current()
    try:
        return json.loads(AESGCM(key(pw, salt, iters)).decrypt(iv, ct, None))
    except InvalidTag:
        sys.exit("비밀번호가 맞지 않습니다.")


def data_of(html):
    return json.JSONDecoder().raw_decode(html, html.index("window.__HAKJEOM__=") + 19)[0]


def neutral_ics(ics):
    """구독 주소는 비밀번호를 걸 수 없어, 날짜와 알림만 남기고 제목·설명을 지웁니다."""
    lines = re.sub(r"\r?\n[ \t]", "", ics).splitlines()
    out, n, alarm = [], 0, False
    for l in lines:
        name = re.split("[:;]", l, maxsplit=1)[0]
        if l == "BEGIN:VEVENT":
            n += 1
        alarm = l == "BEGIN:VALARM" or (alarm and l != "END:VALARM")
        if name in ("BEGIN", "END", "VERSION", "CALSCALE", "METHOD", "X-WR-TIMEZONE", "TZID", "TZOFFSETFROM", "TZOFFSETTO",
                    "TZNAME", "DTSTART", "DTEND", "DTSTAMP", "SEQUENCE", "ACTION", "TRIGGER"):
            out.append(l)
        elif name == "PRODID":
            out.append("PRODID:-//hakjeom//KO")
        elif name == "X-WR-CALNAME":
            out.append("X-WR-CALNAME:학점 일정")
        elif name == "UID":
            out.append(f"UID:hakjeom-{n}@e-hakjeom.local")
        elif name == "SUMMARY":
            out.append("SUMMARY:[학점] 일정 있음 · 앱에서 확인")
        elif name == "DESCRIPTION" and alarm:
            out.append("DESCRIPTION:학점 일정 · 앱에서 확인")
    return "\r\n".join(out) + "\r\n"


def secrets_in(payload):
    """공개 파일에 있으면 안 되는 글귀들"""
    found = {e["t"] for e in payload["일정"]}

    def walk(v):
        if isinstance(v, dict):
            for x in v.values(): walk(x)
        elif isinstance(v, list):
            for x in v: walk(x)
        elif isinstance(v, str):
            for part in re.split(r"[\n·|,()「」]|\*\*| {2,}", v):
                if len(re.findall("[가-힣]", part)) >= 4: found.add(part.strip())
    walk(data_of(payload["index.html"]))
    return found - PUBLIC_OK


def lock(src, pw, new_pw):
    html = (src / "index.html").read_text("utf-8")
    if 'id="ct"' in html:
        sys.exit("원본폴더의 index.html 이 이미 잠긴 파일입니다.")
    if (src / "일정.json").exists():
        sched = json.loads((src / "일정.json").read_text("utf-8"))
    else:
        sw = (src / "sw.js").read_text("utf-8")
        sched = json.JSONDecoder().raw_decode(sw, sw.index("const 일정 = ") + len("const 일정 = "))[0]
    payload = {"index.html": html, "일정": sched, "hakjeom.ics": (src / "hakjeom.ics").read_bytes().decode("utf-8")}
    old = current()
    if old and not new_pw:
        decrypt(pw)                      # 오타로 다른 비밀번호가 되는 일을 막음
        salt, iters = old[0], old[2]     # 그대로 둬야 기억해 둔 기기가 다시 묻지 않음
    else:
        salt, iters = os.urandom(16), ITER
    iv = os.urandom(12)
    ct = AESGCM(key(pw, salt, iters)).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
    page = (REPO / "tools/lock-shell.html").read_text("utf-8")
    for k, v in {"__SALT__": b64(salt), "__IV__": b64(iv), "__ITER__": str(iters), "__CT__": b64(ct)}.items():
        page = page.replace(k, v)
    sw = re.sub(r'const VERSION = "[^"]*"', f'const VERSION = "hakjeom-{hashlib.sha256(page.encode()).hexdigest()[:10]}"',
                (REPO / "sw.js").read_text("utf-8"))
    files = {"index.html": page.encode(), "sw.js": sw.encode(), "hakjeom.ics": neutral_ics(payload["hakjeom.ics"]).encode()}

    # 쓰기 전에 새는 글귀가 없는지 검사
    others = {p.relative_to(REPO).as_posix(): p.read_bytes() for p in REPO.rglob("*")
              if p.is_file() and ".git" not in p.relative_to(REPO).parts and p.suffix not in (".png", ".pyc")}
    words = secrets_in(payload)
    leaks = [(n, w) for n, b in {**others, **files}.items() for w in words if w in b.decode("utf-8", "replace")]
    if leaks:
        for n, w in leaks[:20]: print("  새는 글귀:", n, "→", w)
        sys.exit("멈춤: 공개 파일에 원본 글귀가 있습니다. 아무것도 쓰지 않았습니다.")
    for n, b in files.items():
        (REPO / n).write_bytes(b)
    print(f"잠갔습니다. 판 {data_of(html)['판']} · 글귀 {len(words)}개 검사, 새는 것 없음")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("lock", "unlock"):
        sys.exit(__doc__)
    src = Path(sys.argv[2]).resolve()
    if src == REPO or REPO in src.parents:
        sys.exit("원본폴더는 저장소 밖이어야 합니다. 저장소 안에 두면 실수로 공개될 수 있습니다.")
    pw = os.environ.get("HAKJEOM_PW") or getpass.getpass("비밀번호: ")
    if sys.argv[1] == "lock":
        return lock(src, pw, "--new-password" in sys.argv)
    p = decrypt(pw)
    src.mkdir(parents=True, exist_ok=True)
    if any((src / n).exists() for n in ("index.html", "일정.json", "hakjeom.ics")):
        sys.exit("원본폴더에 이미 파일이 있습니다. 덮어쓰지 않으려고 멈췄습니다. 빈 폴더를 쓰세요.")
    (src / "index.html").write_bytes(p["index.html"].encode())
    (src / "hakjeom.ics").write_bytes(p["hakjeom.ics"].encode())
    (src / "일정.json").write_text(json.dumps(p["일정"], ensure_ascii=False, indent=1), "utf-8")
    print("원본을 꺼냈습니다:", src)


main()
