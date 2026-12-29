# 15.10(그리고 13.8의 대안) Claude 대화창(Claude Desktop 또는 claude.ai)에 붙여 넣을 프롬프트를 만듭니다.
#   사용법: python practice/claude_prompt.py "질문" [출장번호]
#   - 질문과 뜻이 가까운 규정 조항 12개를 13장의 rule_vector로 찾습니다.
#   - 출장번호(예: T-110)를 주면 15장의 업무 그래프에서 그 출장의 기록과 승인 요건 점검 결과를 더합니다.
#   - 결과는 화면에 출력하고 workspace/practice/claude_prompt.txt에도 저장합니다.
import os
import sys
from pathlib import Path

from neo4j import GraphDatabase

from app.services.embed import encode

if len(sys.argv) < 2:
    print('사용법: python practice/claude_prompt.py "질문" [출장번호]')
    sys.exit(2)
question = sys.argv[1]
trip_id = sys.argv[2].upper() if len(sys.argv) > 2 else ''

driver = GraphDatabase.driver(os.environ['NEO4J_URI'], auth=('neo4j', os.environ['LAB_NEO4J_PASSWORD']))
with driver, driver.session(database='neo4j') as s:
    # 1) 규정 검색: 질문을 벡터로 바꿔 가까운 조항 12개를 찾는다 (13장)
    v = encode([question], query=True)[0]
    rules = s.run("CALL db.index.vector.queryNodes('rule_vector', 12, $v) YIELD node "
                  "RETURN node.section AS section, node.text AS text", v=v).data()
    facts = []
    if trip_id:
        # 2) 업무 기록: 지금 쓰는 적재본에서 출장 주변 사실을 모은다 (15장)
        r = s.run("""
            MATCH (m:LabMeta {id: 'graph_active'})
            MATCH (t:OntoEntity {id: $tid, snapshot: m.snapshot})-[:TRAVELER]->(p)
            OPTIONAL MATCH (p)-[:BELONGS_TO]->(d)
            OPTIONAL MATCH (d)-[:HEADED_BY]->(head)
            OPTIONAL MATCH (t)-[:DESTINATION]->(loc)<-[:APPLIES_TO]-(rate)-[:BASED_ON]->(c)
            OPTIONAL MATCH (q)-[:FOR_TRIP]->(t)
            OPTIONAL MATCH (q)-[:HAS_APPROVAL]->(a)-[:APPROVED_BY]->(ap)
            RETURN t.start_date AS start, t.end_date AS end, p.name AS traveler, d.name AS dept,
                   head.name AS head, loc.name AS place, rate.amount AS amount, c.id AS clause,
                   q.id AS request, q.status AS status,
                   collect(DISTINCT a.id + ' ' + a.status + ' (' + ap.name + ')') AS approvals""",
                  tid=trip_id).single()
        if not r:
            print('업무 그래프에서', trip_id, '을(를) 찾지 못했습니다. 15.1의 적재를 확인하세요.')
            sys.exit(1)
        facts = [f"출장 {trip_id}: {r['traveler']}({r['dept']}), {r['place']}, {r['start']} ~ {r['end']}",
                 f"소속 부서장: {r['head']}",
                 f"신청서 {r['request']}: 상태 {r['status']}, 승인 기록 {', '.join(r['approvals']) or '없음'}",
                 f"출장지 숙박비 1인 1박 기본상한: {r['amount']}원 (근거 조항 {r['clause']})"]
        # 3) 승인 요건 점검: 15.9의 점검 질의 결과를 붙인다
        q = Path('data/queries/15-9_approval_check.cypher').read_text(encoding='utf-8').strip().rstrip(';')
        for row in s.run(q).data():
            if row['신청서'] == r['request']:
                facts.append(f"승인 요건 점검(15.9): 숙박 {row['숙박']}, 부서장승인 {row['부서장승인']}, "
                             f"그밖의승인 {row['그밖의승인']}건, 본인승인 {row['본인승인']}")
        # 4) 승인 요건 점검의 근거 조항(제5조 ②·⑤, 별표 2 직원 숙박 국내출장)을 빠짐없이 붙인다
        basis = s.run("MATCH (n:RuleChunk {active: true}) "
                      "WHERE (n.section CONTAINS '제5조' AND (n.text STARTS WITH '②' OR n.text STARTS WITH '⑤')) "
                      "   OR (n.section STARTS WITH '별표 2' AND n.text STARTS WITH '직원 숙박') "
                      "RETURN n.section AS section, n.text AS text ORDER BY n.section, n.text").data()
        seen = {x['text'] for x in rules}
        rules += [x for x in basis if x['text'] not in seen]

lines = ['아래 [회사 규정 발췌]' + ('와 [업무 기록]' if facts else '') + '만 근거로 질문에 답해 주세요.',
         '근거에 없는 내용은 "제공된 발췌문에서 확인되지 않음"이라고 쓰고, 답에는 근거 조항을 괄호로 표시해 주세요.',
         '', '[질문]', question, '', f'[회사 규정 발췌] 조항 {len(rules)}개']
lines += [f"{i}. {x['section']}: {x['text']}" for i, x in enumerate(rules, 1)]
if facts:
    lines += ['', '[업무 기록] 업무 그래프 조회 결과'] + ['- ' + f for f in facts]
text = '\n'.join(lines)
out = Path('workspace/practice/claude_prompt.txt')
out.write_text(text + '\n', encoding='utf-8')
print(text)
print(f'\n(저장: {out.as_posix()} · 규정 {len(rules)}개' + (f' · 업무 기록 {len(facts)}줄' if facts else '') + ')')
