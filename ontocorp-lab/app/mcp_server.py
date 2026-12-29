"""OntoCorp 실습 MCP 서버 (v3.5). 모든 도구는 읽기 전용입니다.

16장에서 Claude Code에 연결해 AI 에이전트의 도구로 사용합니다.
"""
import csv
import os
import logging
from datetime import datetime, timezone
import httpx
from mcp.server.fastmcp import FastMCP
from app import config

# HTTP client info logs can include query-string credentials. Never log request URLs.
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
# v1.5: 'Processing request of type …' 같은 내부 로그를 숨깁니다.
mcp = FastMCP('OntoCorp local lab', log_level='WARNING')

@mcp.tool()
def lookup_trip(trip_id: str) -> dict:
    """레거시 원천 CSV(data/legacy/trips.csv)에서 출장 한 건(예: T-101)의 원본 기록을 그대로 돌려줍니다. 외부 서비스는 부르지 않습니다."""
    with (config.DATA_DIR / 'legacy' / 'trips.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = [row for row in csv.DictReader(f) if row['trip_id'] == trip_id]
    if not rows:
        return {'found':False,'trip_id':trip_id,'source':'data/legacy/trips.csv'}
    return {'found':True,'trip':rows[0],'source':'data/legacy/trips.csv','note':'학습용 고정 원천자료입니다.'}


# ---- v1.8~v2.0: 13~15장에서 만든 RAG 인덱스와 업무 그래프를 조회하는 읽기 전용 도구 ----

@mcp.tool()
def search_rules(question: str, k: int = 5) -> dict:
    """회사 출장 규정(OntoCorp_출장내부규정.docx)에서 질문과 의미가 가까운 조항을 찾습니다.
    13장에서 만든 rule_vector 벡터 인덱스를 사용합니다. 점수는 의미의 가까움일 뿐 정답이나 효력을 보장하지 않습니다."""
    from app.services import neo
    from app.services.embed import encode
    k = max(1, min(int(k), 10))
    try:
        v = encode([question], query=True)[0]
        with neo.driver() as d, d.session(database='neo4j') as s:
            rows = s.run("CALL db.index.vector.queryNodes('rule_vector', $k, $v) YIELD node, score "
                         "WHERE node.active = true RETURN node.section AS section, node.text AS text, "
                         "node.source AS source, node.effective_date AS effective_date, round(score, 3) AS score "
                         "ORDER BY score DESC", k=k, v=v).data()
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': '13장의 RuleChunk 저장과 rule_vector 인덱스가 있는지 확인하세요.'}
    return {'ok': True, 'question': question, 'hits': rows, 'source': 'Neo4j RuleChunk / rule_vector',
            'note': '규정 원문의 후보 문단입니다. 시행일은 원문에 없어 미확인입니다.'}


@mcp.tool()
def trip_context(trip_id: str) -> dict:
    """출장 하나(예: T-101)에 연결된 업무 사실을 업무 그래프에서 모읍니다: 출장자·부서·출장지·기간,
    신청서와 상태, 승인 기록과 승인자, 출장지에 적용되는 숙박 기준과 근거 조항, 그 조항의 원문(15.5의 HAS_TEXT로 이은 13장 검색 단위).
    15.1에서 적재한 그래프를 사용합니다."""
    from app.services import neo
    try:
        with neo.driver() as d, d.session(database='neo4j') as s:
            snap = neo.active_snapshot(s)
            rows = s.run("""
                MATCH (t:OntoEntity {id: $tid, snapshot: $snap})-[:TRAVELER]->(p)
                OPTIONAL MATCH (p)-[:BELONGS_TO]->(dept)
                OPTIONAL MATCH (dept)-[:HEADED_BY]->(head)
                OPTIONAL MATCH (t)-[:DESTINATION]->(loc)
                OPTIONAL MATCH (rate)-[:APPLIES_TO]->(loc)
                OPTIONAL MATCH (rate)-[:BASED_ON]->(clause)-[:PART_OF]->(policy)
                OPTIONAL MATCH (clause)-[:HAS_TEXT]->(txt:RuleChunk)
                OPTIONAL MATCH (q)-[:FOR_TRIP]->(t)
                OPTIONAL MATCH (q)-[:REQUESTED_BY]->(req)
                OPTIONAL MATCH (q)-[:HAS_APPROVAL]->(a)-[:APPROVED_BY]->(ap)
                RETURN t.id AS trip, t.start_date AS start, t.end_date AS end, t.source_ids AS trip_source_ids,
                       p.id AS traveler_id, p.name AS traveler, dept.id AS department_id, dept.name AS department,
                       head.name AS department_head, loc.name AS destination,
                       rate.id AS rate_id, rate.amount AS lodging_limit_krw, rate.unit AS unit,
                       clause.id AS clause_id, clause.name AS clause, txt.section AS clause_section, txt.text AS clause_text,
                       policy.effective_date_status AS effective_date,
                       q.id AS request, q.status AS request_status, req.name AS requester,
                       collect(DISTINCT {approval: a.id, decision: a.status, approver: ap.name}) AS approvals""",
                         tid=trip_id, snap=snap).data()
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': '15.1의 그래프 적재(graph_active)가 있는지 확인하세요.'}
    if not rows:
        return {'ok': False, 'trip_id': trip_id, 'message': '활성 그래프에서 출장을 찾지 못했습니다.'}
    r = rows[0]
    r['approvals'] = [x for x in r['approvals'] if x.get('approval')]
    return {'ok': True, 'context': r, 'source': 'Neo4j OntoEntity (graph_active ' + snap[:12] + ')',
            'note': '그래프에 기록된 사실만 돌려줍니다. 없는 승인 기록은 만들지 않습니다.'}


@mcp.tool()
def list_requests(status: str = '') -> dict:
    """출장신청서 목록을 업무 그래프에서 조회합니다. status(APPROVED, SUBMITTED, REJECTED, DRAFT)를 주면 그 상태만 돌려줍니다.
    각 신청서의 출장, 신청자, 출장지, 승인 기록 개수를 함께 돌려줍니다."""
    from app.services import neo
    try:
        with neo.driver() as d, d.session(database='neo4j') as s:
            snap = neo.active_snapshot(s)
            rows = s.run("""
                MATCH (q:OntoEntity {kind: 'TravelRequest', snapshot: $snap})-[:FOR_TRIP]->(t)
                WHERE $status = '' OR q.status = $status
                OPTIONAL MATCH (q)-[:REQUESTED_BY]->(p)
                OPTIONAL MATCH (t)-[:DESTINATION]->(loc)
                OPTIONAL MATCH (q)-[:HAS_APPROVAL]->(a)
                RETURN q.id AS request, q.status AS status, t.id AS trip, p.name AS requester,
                       loc.name AS destination, count(a) AS approval_records
                ORDER BY request""", snap=snap, status=status.strip().upper()).data()
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': '15.1의 그래프 적재(graph_active)가 있는지 확인하세요.'}
    return {'ok': True, 'count': len(rows), 'requests': rows, 'source': 'Neo4j OntoEntity (graph_active)'}


# ---- v2.0: 규칙은 코드로. 승인 요건(제5조 ②·⑤)을 항상 같은 방법으로 점검하는 도구 ----
APPROVAL_QUERY = config.DATA_DIR / 'queries' / '15-9_approval_check.cypher'
APPROVAL_RULES = [
    {'rule': '제5조 ②, 별표 2', 'requirement': '소속 부서장의 승인'},
    {'rule': '제5조 ②, 별표 2', 'requirement': '숙박 포함 국내출장은 본부장 또는 본부장 권한의 위임자 승인을 더 받음'},
    {'rule': '제5조 ⑤', 'requirement': '출장자 본인은 자신의 출장을 승인할 수 없음. 본인이 승인권자이면 직상위 승인권자가 처리'},
]


def _judge(row: dict) -> dict:
    checks, missing = [], []
    dept = row['부서장승인']
    if dept == '있음':
        checks.append({**APPROVAL_RULES[0], 'result': '충족'})
    elif dept == '본인이 부서장':
        checks.append({**APPROVAL_RULES[0], 'result': '출장자가 부서장 본인이므로 직상위 승인권자의 승인이 필요'})
        missing.append('직상위 승인권자 승인')
    else:
        checks.append({**APPROVAL_RULES[0], 'result': '기록 없음'})
        missing.append('부서장 승인')
    if not row['숙박']:
        checks.append({**APPROVAL_RULES[1], 'result': '해당 없음(무숙박)'})
    elif row['그밖의승인'] > 0:
        checks.append({**APPROVAL_RULES[1], 'result': f"부서장 외 승인 {row['그밖의승인']}건 있음(본부장·위임자인지는 조직 데이터로 확인)"})
    else:
        checks.append({**APPROVAL_RULES[1], 'result': '기록 없음'})
        missing.append('본부장 또는 위임자 승인')
    if row['본인승인']:
        checks.append({**APPROVAL_RULES[2], 'result': '위반: 출장자 본인의 승인 기록이 있음'})
        missing.append('본인 승인 제외')
    else:
        checks.append({**APPROVAL_RULES[2], 'result': '문제 없음'})
    status = row['상태']
    if status == 'REJECTED':
        verdict = '반려된 신청서(승인 요건 점검 대상 아님)'
    elif status == 'DRAFT':
        verdict = '작성 중(제출 전). 제출하면 필요한 승인: ' + ', '.join(missing or ['없음'])
    elif missing:
        verdict = '승인 요건 미충족: ' + ', '.join(missing) + ' 기록이 없음'
        if status == 'APPROVED':
            verdict += ' (원천 상태값은 APPROVED)'
    elif row['숙박'] and row['그밖의승인'] > 0:
        verdict = '추가 승인 기록 있음: 본부장 또는 위임자의 권한 확인 필요'
    else:
        verdict = '승인 요건에 해당하는 기록이 모두 있음'
    return {'request': row['신청서'], 'status': status, 'traveler': row['출장자'],
            'lodging': row['숙박'], 'checks': checks, 'verdict': verdict}


@mcp.tool()
def check_approval(request_id: str = '') -> dict:
    """출장신청서의 승인 요건을 규정 제5조 ②·⑤와 별표 2에 따라 점검합니다. 규칙을 코드로 정해 둔 점검이라
    같은 그래프에서는 항상 같은 결과를 돌려줍니다. request_id(예: Q-101)를 주면 그 신청서만, 비우면 전체를 점검합니다.
    15.9의 점검 질의(data/queries/15-9_approval_check.cypher)를 그대로 실행합니다.
    조직 데이터에 본부와 위임 기록이 없으므로, 본부장 승인은 '부서장 외 승인 기록'이 있는지로만 확인합니다."""
    from app.services import neo
    query = APPROVAL_QUERY.read_text(encoding='utf-8').strip().rstrip(';')
    try:
        with neo.driver() as d, d.session(database='neo4j') as s:
            snap = neo.active_snapshot(s)
            rows = s.run(query).data()
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': '15.1의 그래프 적재(graph_active)가 있는지 확인하세요.'}
    rid = request_id.strip().upper()
    if rid:
        rows = [r for r in rows if r['신청서'] == rid]
        if not rows:
            return {'ok': False, 'request_id': rid, 'message': '활성 그래프에서 신청서를 찾지 못했습니다.'}
    return {'ok': True, 'count': len(rows), 'results': [_judge(r) for r in rows], 'rules': APPROVAL_RULES,
            'source': 'Neo4j OntoEntity (graph_active ' + snap[:12] + ') + data/queries/15-9_approval_check.cypher',
            'note': '그래프에 적재된 승인 기록만 봅니다. 기록이 없다는 것은 승인되지 않았다는 확정이 아니라, '
                    '결재 시스템 원본이나 위임 기록을 확인해야 한다는 뜻입니다.'}


@mcp.tool()
async def search_lodging(area: str = '제주') -> dict:
    """한국관광공사 TourAPI에서 지역(제주, 서울, 부산, 대전, 대구)의 숙박시설 정보를 조회합니다(선택).
    TOUR_API_KEY가 없으면 호출하지 않고 NOT_CONFIGURED를 돌려줍니다. 요금·예약 가능 여부는 알 수 없습니다."""
    codes={'제주':'39','서울':'1','부산':'6','대전':'3','대구':'4'}
    api_key=os.getenv('TOUR_API_KEY','').strip()
    if not api_key:
        return {'status':'NOT_CONFIGURED','source':'TourAPI','message':'TOUR_API_KEY 미설정. 실제 데이터를 호출하지 않았습니다.'}
    if area not in codes:return {'status':'UNSUPPORTED_AREA','source':'TourAPI','message':'지원 지역: '+', '.join(codes)}
    params={'serviceKey':api_key,'MobileOS':'ETC','MobileApp':'OntoCorpLab','_type':'json','areaCode':codes[area],'numOfRows':10,'pageNo':1,'arrange':'A'}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp=await client.get('https://apis.data.go.kr/B551011/KorService2/searchStay2',params=params)
            resp.raise_for_status(); body=resp.json()
        response=body.get('response',{});head=response.get('header',{})
        if head.get('resultCode') not in ('0000','00'):
            return {'status':'API_ERROR','source':'TourAPI','code':str(head.get('resultCode','')),'message':str(head.get('resultMsg',''))}
        raw=response.get('body',{}).get('items',{})
        items=raw.get('item',[]) if isinstance(raw,dict) else []
        if isinstance(items,dict):items=[items]
        return {'status':'OK','source':'한국관광공사 TourAPI','area':area,'queried_at':datetime.now(timezone.utc).isoformat(),'items':[{'id':str(x.get('contentid','')),'name':x.get('title',''),'address':x.get('addr1','')} for x in items], 'note':'시설 정보입니다. 실시간 요금·예약 가능 여부는 별도 확인이 필요합니다.'}
    except httpx.TimeoutException:
        return {'status':'TIMEOUT','source':'TourAPI','message':'응답 시간이 초과되었습니다.'}
    except Exception:
        return {'status':'ERROR','source':'TourAPI','message':'응답을 확인할 수 없습니다. 네트워크와 인증 설정을 확인하세요.'}

if __name__=='__main__':
    mcp.run(transport='stdio')
