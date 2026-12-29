# 5장 실습: 같은 질문으로 기본 RAG, 다단계 RAG, GraphRAG의 검색 결과를 비교합니다.
# 규정 원문에서 관련 문장을 발췌해 보여 줄 뿐, AI가 문장을 만들지는 않습니다(--demo).
# 실행 예: docker compose exec admin python practice/rag_trip.py --mode basic --demo
import argparse
import re
import sys
import unicodedata

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

POLICY = 'data/docs/OntoCorp_출장내부규정.docx'
EXAMPLE = '홍길동 대리의 제주도 숙박 국내출장 승인과 본인 승인, 위임 요건은?'

# 질문에서 찾을 업무 용어. '숙박'은 '무숙박'과 구분합니다.
TERMS = {
    '국내출장': r'국내출장',
    '숙박': r'(?<!무)숙박',
    '승인': r'승인',
    '본인': r'본인',
    '위임': r'위임',
    '부서장': r'부서장',
    '본부장': r'본부장',
    '출장자': r'출장자',
}
CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮'

# GraphRAG: 원문을 살펴본 사람이 미리 적어 둔 관계 목록 (출발점, 관계, 도착점)
EDGES = [
    ('숙박 국내출장 승인', '필요 승인', '제5조 제2항'),
    ('숙박 국내출장 승인', '검토 조건', '본인 승인'),
    ('본인 승인', '규정 근거', '제5조 제5항'),
    ('숙박 국내출장 승인', '검토 조건', '권한 위임'),
    ('권한 위임', '규정 근거', '제5조 제5항'),
]
CONDITION_TERM = {'본인 승인': '본인', '권한 위임': '위임'}

# 예시 질문의 답에 들어 있어야 할 다섯 가지 표현
CHECKS = [
    ('부서장 승인', ['부서장의 승인']),
    ('본부장 또는 위임받은 자 승인', ['본부장 또는 본부장의 해당 권한을 위임받은 자']),
    ('출장자 본인 승인 금지', ['자신의 출장을 승인할 수 없다']),
    ('위임 대상 업무와 금액 범위', ['대상 업무', '금액 범위']),
    ('위임 기간과 위임자 기록', ['기간과 위임자']),
]
WIDTH = 72   # 화면 한 줄의 너비 (한글 한 글자 = 2칸)


def load_chunks(path):
    """Word의 문단과 표를 읽어 '제5조 제2항'처럼 조항 번호를 붙인 검색 자료를 만듭니다."""
    doc = Document(path)
    chunks, article, annex = [], None, None
    for el in doc.element.body.iterchildren():
        tag = el.tag.rsplit('}', 1)[-1]
        if tag == 'p':
            text = Paragraph(el, doc).text.strip()
            if not text:
                continue
            m = re.match(r'(제\d+조)\s', text)
            if m and len(text) < 40:          # 조 제목 문단
                article, annex = m.group(1), None
                continue
            m = re.match(r'(별표 \d+)', text)
            if m:
                annex, article = m.group(1), None
                continue
            if text[0] in CIRCLED and article:
                label = f'{article} 제{CIRCLED.index(text[0]) + 1}항'
                chunks.append({'label': label, 'text': text[1:].strip()})
            elif article:
                chunks.append({'label': article, 'text': text})
        elif tag == 'tbl' and annex:
            table = Table(el, doc)
            for row in table.rows[1:]:
                cells = [c.text.strip() for c in row.cells]
                chunks.append({'label': f'{annex} {cells[0]}', 'text': ' / '.join(cells)})
    for k, c in enumerate(chunks):
        c['order'] = k
    return chunks


def question_terms(question):
    return [w for w, pat in TERMS.items() if re.search(pat, question)]


def matched(text, terms):
    return [w for w in terms if re.search(TERMS[w], text)]


def rank(chunks, terms):
    """관련 단어가 많이 들어 있는 조항부터 돌려줍니다. 같으면 문서에서 앞선 조항이 먼저입니다."""
    scored = [(len(matched(c['text'], terms)), c) for c in chunks]
    scored = [(s, c) for s, c in scored if s > 0]
    scored.sort(key=lambda sc: (-sc[0], sc[1]['order']))
    return [c for _, c in scored]


def basic(chunks, question):
    terms = question_terms(question)
    selected = rank(chunks, terms)[:1]           # 이번 실습은 상위 조항 하나만 고릅니다.
    return [(c, terms) for c in selected], []


def multi(chunks, question):
    terms = question_terms(question)
    initial = [w for w in terms if w not in ('본인', '위임')]
    first = rank(chunks, initial)[:1]
    # 질문에 본인 승인이나 위임이 있으면 추가로 찾습니다.
    followup = [w for w in ('본인', '위임') if w in terms]
    found = [(c, initial) for c in first]
    if first and followup:
        query = ['출장자', '승인'] + followup
        extra = rank(chunks, query)[:1]
        found += [(c, query) for c in extra if c not in first]   # 같은 조항은 한 번만
    return found, []


def graph(chunks, question):
    terms = question_terms(question)
    by_label = {c['label']: c for c in chunks}
    for _, _, end in EDGES:
        if end.startswith('제') and end not in by_label:
            sys.exit(f'관계 목록의 조항을 문서에서 찾지 못했습니다: {end}')
    start = '숙박 국내출장 승인'
    if not {'숙박', '국내출장', '승인'} <= set(terms):
        return [], []
    paths = []

    def walk(node, path):
        for a, rel, b in EDGES:
            if a != node:
                continue
            if rel == '검토 조건' and CONDITION_TERM[b] not in terms:
                continue
            step = path + [rel, b]
            if b in by_label:
                paths.append(step)
            else:
                walk(b, step)
    walk(start, [start])
    labels = []
    for p in paths:
        if p[-1] not in labels:
            labels.append(p[-1])
    return [(by_label[x], terms) for x in labels], paths


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=다\.)\s+', text) if s.strip()]


def excerpt(chunk, terms):
    """조항에서 검색어를 담은 문장을 골라 문서 순서대로 돌려줍니다."""
    sents = sentences(chunk['text'])
    left, chosen = set(terms), []
    while left:
        best = max(range(len(sents)), key=lambda i: (len(set(matched(sents[i], left))), -i))
        hit = set(matched(sents[best], left))
        if not hit:
            break
        chosen.append(best)
        left -= hit
    return [(i, sents[i]) for i in sorted(chosen)]


def width(s):
    return sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in s)


def wrap(line):
    out, cur = [], ''
    for word in line.split(' '):
        cand = f'{cur} {word}' if cur else word
        if cur and width(cand) > WIDTH:
            out.append(cur)
            cur = word
        else:
            cur = cand
    out.append(cur)
    return out


def answer_lines(found):
    lines = []
    for chunk, terms in found:
        picked = excerpt(chunk, terms)
        for n, (i, s) in enumerate(picked):
            if n == 0:
                s = f"[{chunk['label']}] {s}"
            if n + 1 < len(picked) and picked[n + 1][0] != i + 1:
                s += ' …'                      # 사이의 문장을 건너뜀
            lines += wrap(s)
    return lines


def evaluate(text):
    print('[답변 평가 — 핵심 표현 포함률]')
    hits = 0
    for name, needles in CHECKS:
        ok = all(n in text for n in needles)
        hits += ok
        print(f"{name}: {'포함' if ok else '빠짐'}")
    print(f'핵심 표현 포함률: {hits}/{len(CHECKS)} ({hits / len(CHECKS) * 100:.1f}%)')
    print('문구 포함 여부만 확인합니다. 원문과 답변을 직접 대조하세요.')


def main():
    ap = argparse.ArgumentParser(description='5장 세 가지 RAG 비교 실습')
    ap.add_argument('--mode', choices=['basic', 'multi', 'graph'], default='basic')
    ap.add_argument('--demo', action='store_true', help='규정 원문 발췌만 보여 줍니다 (AI 생성 없음)')
    ap.add_argument('--question', help='질문을 미리 적어 둘 때 씁니다')
    args = ap.parse_args()
    if not args.demo:
        print('이 실습 코드는 --demo(규정 원문 발췌)로 실행합니다. 생성 모델을 붙인 답변은 13장과 16장에서 만듭니다.')
    if args.question:
        question = args.question.strip()
        print(f'질문: {question}')
    else:
        question = input('질문: ').strip()
        if not question:                       # 빈칸으로 Enter를 누르면 책의 예시 질문을 씁니다.
            question = EXAMPLE
            print(f'(책의 예시 질문) {question}')
    terms = question_terms(question)
    if not ('승인' in terms or '위임' in terms) or not ({'국내출장', '숙박'} & set(terms)):
        print('이 학습용 코드는 숙박을 포함한 국내출장의 승인·위임 질문만 처리합니다.')
        return
    chunks = load_chunks(POLICY)
    found, paths = {'basic': basic, 'multi': multi, 'graph': graph}[args.mode](chunks, question)
    print('[검색된 조항]')
    print(', '.join(c['label'] for c, _ in found) or '찾지 못함')
    for p in paths:
        print('관계 경로: ' + ' → '.join(p))
    print()
    print('[답변 — 규정 원문 발췌, AI 생성 아님]')
    lines = answer_lines(found)
    print('\n'.join(lines))
    print()
    if re.sub(r'\s+', ' ', question) == EXAMPLE:
        evaluate(' '.join(s for c, t in found for _, s in excerpt(c, t)))
    else:
        print('핵심 표현 포함률은 책의 예시 질문에서만 계산합니다.')
    print('실제 승인과 개별 위임 여부는 별도 기록을 확인해야 합니다.')


if __name__ == '__main__':
    main()
