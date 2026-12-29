# 장 끝 체크포인트: 그 장에서 만든 결과가 책의 기대값과 같은지 한 번에 확인합니다.
#   사용법: python practice/checkpoint.py 13      (13, 14, 15, 16)
#   데이터를 바꾸지 않고 읽기만 합니다. 관리자 화면을 쓰는 정식 검증은 17장에서 합니다.
import asyncio
import json
import os
import sys
from pathlib import Path

W = Path('workspace')
passed = []


def check(label, actual, expected, ok, hint):
    passed.append(ok)
    print(f"[{'통과' if ok else '다름'}] {label}: {actual}  (기대값: {expected})")
    if not ok:
        print(f"        → {hint}")


def same(label, actual, expected, hint):
    check(label, actual, expected, actual == expected, hint)


def session():
    from neo4j import GraphDatabase
    d = GraphDatabase.driver(os.environ['NEO4J_URI'], auth=('neo4j', os.environ['LAB_NEO4J_PASSWORD']))
    return d, d.session(database='neo4j')


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


def ch13():
    same('검색 단위 (workspace/rag/chunks.json)', len(load_json(W / 'rag/chunks.json')), 100, '13.3을 다시 진행합니다.')
    vec = load_json(W / 'rag/vectors.json')
    shape = f"{len(vec)}개 × {len(vec[0]['embedding'])}차원" if vec else '없음'
    same('벡터 (workspace/rag/vectors.json)', shape, '100개 × 384차원', '13.4를 다시 진행합니다.')
    d, s = session()
    with d, s:
        r = s.run('MATCH (n:RuleChunk {active: true}) RETURN count(n) AS n, count(DISTINCT n.section) AS sec, '
                  'min(size(n.embedding)) AS lo, max(size(n.embedding)) AS hi').single()
        same('Neo4j RuleChunk (개수 / 조항 / 차원)', f"{r['n']} / {r['sec']} / {r['lo']}~{r['hi']}",
             '100 / 23 / 384~384', '13.5를 다시 진행합니다.')
        idx = s.run("SHOW VECTOR INDEXES YIELD name, state WHERE name = 'rule_vector' RETURN state").single()
        same('벡터 인덱스 rule_vector', idx['state'] if idx else '없음', 'ONLINE', '13.6의 CREATE VECTOR INDEX를 실행합니다.')
        n = s.run('MATCH (q:RagQuestion) RETURN count(q) AS n').single()['n']
        check('저장한 질문 (RagQuestion)', f'{n}개', '1개 이상', n >= 1, '13.7의 1단계를 진행합니다.')
        if idx:
            from app.services.embed import encode
            v = encode(['제주 출장 숙박비는 1박에 얼마까지인가요?'], query=True)[0]
            top = s.run("CALL db.index.vector.queryNodes('rule_vector', 1, $v) YIELD node "
                        'RETURN node.section AS section', v=v).single()
            sec = top['section'].split(' ')[-3:] if top else ['없음']
            check('검색 시험: "제주 출장 숙박비는…"의 1위', ' '.join(sec), '제10조 국내 숙박비',
                  top is not None and '제10조' in top['section'], '13.3~13.6 결과를 확인합니다.')


TRIP_RATES = '''PREFIX oc: <https://example.org/ontocorp/schema#>
SELECT ?trip ?amount WHERE { ?trip a oc:DomesticTrip ; oc:destination ?place .
  ?rate oc:appliesTo ?place ; oc:amount ?amount . }'''


def ch14():
    from pyshacl import validate
    from rdflib import Graph
    from rdflib.compare import isomorphic
    from app.services.ontology_schema import load_reader_schema
    onto = W / 'ontology'

    def triples(p):
        return len(Graph().parse(p, format='turtle')) if p.exists() else '없음'

    schema = None
    try:
        schema = load_reader_schema(onto / 'ontocorp-schema.ttl')
        schema_result = '필수 클래스·속성 및 계층 확인'
    except ValueError as exc:
        schema_result = str(exc)
    check('Protégé OWL 설계도', schema_result, '필수 클래스·속성 및 계층 확인',
          schema is not None, '14.4~14.6에서 설계도의 이름·주소와 계층을 확인합니다.')

    try:
        data = Graph().parse(onto / 'ontocorp-data.ttl', format='turtle')
    except Exception:
        data = None
    same('CSV 변환 데이터 트리플', len(data) if data is not None else '없음', 287,
         '14.7에서 CSV 변환을 실행합니다.')
    try:
        graph = Graph().parse(onto / 'ontocorp-protege.ttl', format='turtle')
    except Exception:
        graph = None
    # CSV의 원천번호가 업무 개체의 관계로 올바르게 이어졌는지 검사합니다.
    from rdflib import Namespace
    oc = Namespace('https://example.org/ontocorp/schema#')
    ids = Namespace('https://example.org/ontocorp/')
    paths = ((ids['Q-101'], oc.forTrip, ids['T-101']),
             (ids['Q-101'], oc.requestedBy, ids['P-101']),
             (ids['T-101'], oc.traveler, ids['P-101']),
             (ids['P-101'], oc.belongsTo, ids['D-101']))
    path_ok = data is not None and all(edge in data for edge in paths)
    check('Q-101 출장·신청자·부서 연결', '확인' if path_ok else '확인 필요', '확인', path_ok,
          '14.7의 CSV 변환과 공통 식별자를 확인합니다.')

    combined_ok = schema is not None and data is not None and graph is not None and isomorphic(schema + data, graph)
    check('설계도와 데이터가 합본에 반영됨', '확인' if combined_ok else '확인 필요', '확인', combined_ok,
          '설계도를 수정했다면 14.7의 CSV 변환을 다시 실행합니다.')
    if graph is None:
        same('SHACL 검사', '파일 없음', 'Conforms: True', '14.7의 CSV 변환을 실행합니다.')
        same('SPARQL 출장별 숙박 기준', '파일 없음', '10행', '14.7의 CSV 변환을 실행합니다.')
        return
    try:
        ok = validate(graph, shacl_graph=Graph().parse(onto / 'shapes.ttl', format='turtle'))[0]
        shacl_result = 'Conforms: ' + str(ok)
    except Exception:
        shacl_result = '검사 파일 또는 문법 확인 필요'
    same('SHACL 검사', shacl_result, 'Conforms: True', '14.9의 검사 결과를 확인합니다.')
    same('SPARQL 출장별 숙박 기준', f'{len(graph.query(TRIP_RATES))}행', '10행',
         '14.7의 변환 결과와 14.10의 질의를 확인합니다.')


def ch15():
    d, s = session()
    with d, s:
        m = s.run("MATCH (m:LabMeta {id: 'graph_active'}) RETURN m.snapshot AS snap").single()
        if not m:
            check('활성 그래프 (graph_active)', '없음', '있음', False, '15.1의 적재를 진행합니다.')
            return
        snap = m['snap']
        r = s.run('MATCH (n:OntoEntity {snapshot: $s}) OPTIONAL MATCH (n)-[r]->(:OntoEntity {snapshot: $s}) '
                  'RETURN count(DISTINCT n) AS n, count(r) AS r', s=snap).single()
        same('활성 그래프 (업무 개체 / 관계)', f"{r['n']} / {r['r']}", '58 / 90', '15.1의 적재를 다시 진행합니다.')
        r = s.run('MATCH (t:OntoEntity {id: "T-101", snapshot: $s})-[:DESTINATION]->(loc)<-[:APPLIES_TO]-(rate)'
                  '-[:BASED_ON]->(c) RETURN rate.amount AS a, c.id AS c', s=snap).data()
        same('T-101 숙박 기준과 근거 조항', ' / '.join(f"{x['a']} {x['c']}" for x in r) or '없음', '70000 R-10-1',
             '15.5의 경로(DESTINATION, APPLIES_TO, BASED_ON)를 확인합니다.')
        r = s.run('MATCH (c:OntoEntity {id: "R-10-1", snapshot: $s})-[:HAS_TEXT]->(t:RuleChunk) '
                  'RETURN t.section AS sec', s=snap).data()
        same('R-10-1 조항의 원문 연결 (HAS_TEXT)', f'{len(r)}건', '1건',
             '13장의 검색 단위(RuleChunk)가 있는지 확인하고 15.1의 적재를 다시 진행합니다.')
        r = s.run('MATCH (q:OntoEntity {kind: "TravelRequest", snapshot: $s}) WHERE NOT (q)-[:HAS_APPROVAL]->() '
                  'RETURN q.id AS id ORDER BY id', s=snap).data()
        same('승인 기록이 없는 신청서', ', '.join(x['id'] for x in r), 'Q-104, Q-108, Q-109, Q-110', '15.6을 확인합니다.')
        q = (Path('data/queries/15-9_approval_check.cypher').read_text(encoding='utf-8').strip().rstrip(';'))
        rows = s.run(q).data()
        kinds = {k: sum(1 for x in rows if x['부서장승인'] == k) for k in ('있음', '없음', '본인이 부서장')}
        same('승인 요건 점검: 부서장 승인 (있음 / 없음 / 본인이 부서장)',
             f"{kinds['있음']} / {kinds['없음']} / {kinds['본인이 부서장']}", '5 / 3 / 2', '15.9의 점검 질의를 확인합니다.')
        same('승인 요건 점검: 부서장 외 승인 기록 합계', sum(x['그밖의승인'] for x in rows), 0,
             '15.9의 점검 질의를 확인합니다.')
    from app import graph_mcp as gm
    r = gm.read_cypher("MATCH (m:LabMeta {id: 'graph_active'}) "
                       "MATCH (t:OntoEntity {id: 'T-110', snapshot: m.snapshot})-[:TRAVELER]->(p) RETURN p.name AS name")
    w = gm.read_cypher('MATCH (n) DETACH DELETE n')
    ok = bool(r.get('ok') and r['rows'] and r['rows'][0]['name'] == '정하늘' and not w.get('ok'))
    check('15.10 그래프 조회 도구 (조회 / 변경 차단)', '정상' if ok else '확인 필요', '정상', ok,
          'app/graph_mcp.py와 15.1의 적재를 확인합니다.')


def ch16():
    from app import mcp_server as ms
    names = sorted(t.name for t in asyncio.run(ms.mcp.list_tools()))
    same('MCP 도구 수', len(names), 6, 'app/mcp_server.py를 확인합니다.')
    print('        도구:', ', '.join(names))
    r = ms.search_rules('제주 출장 숙박비는 1박에 얼마까지인가요?', 3)
    ranks = [i + 1 for i, h in enumerate(r.get('hits', [])) if '제10조' in h['section']]
    check('search_rules 제10조 순위 (상위 3개 중)', f'{ranks[0]}위' if ranks else '없음', '1~3위', bool(ranks),
          r.get('hint', '13장의 RuleChunk와 rule_vector를 확인합니다.'))
    r = ms.trip_context('T-101')
    c = r.get('context', {})
    same('trip_context T-101 (기준 / 조항)', f"{c.get('lodging_limit_krw')} / {c.get('clause_id')}", '70000 / R-10-1',
         r.get('hint', '15.1의 적재를 확인합니다.'))
    has_text = '70,000원' in (c.get('clause_text') or '')
    check('trip_context T-101 조항 원문 (15.5 HAS_TEXT)', '있음' if has_text else '없음', '있음', has_text,
          '15.1의 적재에서 규정 원문 연결이 1인지 확인합니다.')
    r = ms.list_requests('SUBMITTED')
    same('list_requests SUBMITTED', f"{r.get('count')}건", '3건', r.get('hint', '15.1의 적재를 확인합니다.'))
    r = ms.check_approval('Q-101')
    v = r['results'][0]['verdict'] if r.get('ok') else '실패'
    check('check_approval Q-101', v, '본부장 또는 위임자 승인 기록이 없음', '본부장' in v,
          r.get('hint', '15.9의 점검 질의 파일을 확인합니다.'))
    same('lookup_trip T-101', ms.lookup_trip('T-101').get('found'), True, 'data/legacy/trips.csv를 확인합니다.')
    r = asyncio.run(ms.search_lodging('제주'))
    print(f"[참고] search_lodging: {r.get('status')} (키가 없으면 NOT_CONFIGURED가 정상)")


CHAPTERS = {'13': ch13, '14': ch14, '15': ch15, '16': ch16}

if __name__ == '__main__':
    ch = sys.argv[1] if len(sys.argv) > 1 else ''
    if ch not in CHAPTERS:
        print('사용법: python practice/checkpoint.py 13|14|15|16')
        sys.exit(2)
    print(f'[{ch}장 체크포인트]')
    try:
        CHAPTERS[ch]()
    except Exception as e:
        passed.append(False)
        print('[오류]', type(e).__name__, str(e)[:200])
    print(f'결과: {len(passed)}개 중 {sum(passed)}개 통과')
    print('이 장의 결과가 책과 같습니다.' if all(passed) else '다른 항목의 안내를 따라 해당 절을 다시 확인합니다.')
    sys.exit(0 if all(passed) else 1)
