"""15.10 Claude Desktop용 업무 그래프 조회 MCP 서버 (v3.5). 도구 두 개는 모두 읽기 전용입니다.

Claude Desktop이 다음 명령으로 실행합니다(practice/claude_desktop_config.json 참고).
    docker compose -f C:\\ontocorp-lab\\compose.yaml exec -T admin python -m app.graph_mcp
- graph_schema: 업무 그래프에 어떤 개체·관계·속성이 있는지 알려 줍니다.
- read_cypher: Claude가 작성한 Cypher를 읽기 전용 트랜잭션으로 실행합니다.
"""
import re

from mcp.server.fastmcp import FastMCP
from neo4j import unit_of_work

mcp = FastMCP('OntoCorp 업무 그래프', log_level='WARNING')

# 데이터를 바꾸는 Cypher는 실행하지 않습니다(읽기 전용 트랜잭션으로 한 번 더 막습니다).
WRITE = re.compile(r'\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD\s+CSV|FOREACH)\b|\bCALL\s+(dbms|db\.create|apoc)',
                   re.IGNORECASE)
MAX_ROWS = 50


def _clean(v):
    """결과를 JSON으로 돌려줄 수 있게 정리합니다. 384차원 벡터(embedding)는 빼고, 긴 원문은 줄입니다."""
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items() if k != 'embedding'}
    if isinstance(v, list):
        if len(v) > 50 and all(isinstance(x, float) for x in v):
            return f'[숫자 {len(v)}개 생략]'
        return [_clean(x) for x in v]
    if isinstance(v, str) and len(v) > 600:
        return v[:600] + ' …(줄임)'
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return str(v)                                   # 날짜 등은 글자로


@mcp.tool()
def graph_schema() -> dict:
    """업무 그래프(15장)에 들어 있는 개체 종류(kind)와 개수, 관계 이름과 방향, 속성 이름을 알려 줍니다.
    Cypher를 쓰기 전에 먼저 호출해 이름과 방향을 확인하세요. 현재 적재본만 보려면 모든 질의를
    MATCH (m:LabMeta {id: 'graph_active'}) 로 시작하고 개체에 snapshot: m.snapshot 조건을 붙입니다."""
    from app.services import neo
    try:
        with neo.driver() as d, d.session(database='neo4j') as s:
            snap = neo.active_snapshot(s)
            kinds = s.run("""
                MATCH (n:OntoEntity {snapshot: $snap})
                WITH n.kind AS kind, n
                UNWIND keys(n) AS key
                WITH kind, count(DISTINCT n) AS n, collect(DISTINCT key) AS keys
                RETURN kind, n AS count, [k IN keys WHERE NOT k IN ['key', 'iri', 'snapshot']] AS properties
                ORDER BY kind""", snap=snap).data()
            rels = s.run("""
                MATCH (a:OntoEntity {snapshot: $snap})-[r]->(b)
                RETURN a.kind AS from_kind, type(r) AS relationship,
                       coalesce(b.kind, labels(b)[0]) AS to_kind, count(*) AS count
                ORDER BY relationship, from_kind""", snap=snap).data()
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': '15.1의 그래프 적재(graph_active)가 있는지 확인하세요.'}
    return {
        'ok': True,
        'labels': {'OntoEntity': '업무 개체(15.1에서 적재). 종류는 kind 속성으로 구분합니다.',
                   'RuleChunk': '규정 원문 검색 단위(13장). section(장·조), text(원문) 속성이 있습니다.',
                   'LabMeta': "현재 적재본 표시. {id: 'graph_active'}의 snapshot 값을 씁니다."},
        'kinds': kinds,
        'relationships': rels,
        'example': "MATCH (m:LabMeta {id: 'graph_active'}) "
                   "MATCH (q:OntoEntity {id: 'Q-101', snapshot: m.snapshot})-[:FOR_TRIP]->(t) RETURN q.id, t.id",
        'note': '관계는 화살표 방향이 있습니다. 승인 요건 같은 규칙은 규정 원문을 확인해 판단하세요.',
    }


@mcp.tool()
def read_cypher(query: str) -> dict:
    """업무 그래프에 Cypher 조회문을 실행하고 결과 행을 돌려줍니다(최대 50행). 읽기 전용이라
    CREATE·MERGE·SET·DELETE 같은 변경 명령은 실행하지 않습니다. 이름과 방향은 graph_schema로 먼저 확인하세요.
    결과는 그래프에 기록된 사실이며, 기록이 없다는 것이 사실이 없다는 뜻은 아닙니다."""
    from app.services import neo
    if WRITE.search(query):
        return {'ok': False, 'error': '읽기 전용 도구입니다. 데이터를 바꾸는 명령은 실행하지 않습니다.'}
    try:
        with neo.driver() as d, d.session(database='neo4j') as s:
            @unit_of_work(timeout=15)                  # 15초가 넘으면 멈춤
            def read(tx):
                result = tx.run(query)
                return [r.data() for r, _ in zip(result, range(MAX_ROWS + 1))]
            rows = s.execute_read(read)                # 읽기 전용 트랜잭션
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300], 'hint': 'graph_schema로 라벨·관계 이름과 방향을 확인한 뒤 다시 작성하세요.'}
    truncated = len(rows) > MAX_ROWS
    rows = _clean(rows[:MAX_ROWS])
    return {'ok': True, 'row_count': len(rows), 'truncated': truncated, 'rows': rows,
            'source': 'Neo4j (읽기 전용 트랜잭션)',
            'note': '그래프에 기록된 사실만 돌려줍니다. 없는 기록을 있다고 하거나, 기록이 없다고 승인되지 않았다고 단정하지 마세요.'}


if __name__ == '__main__':
    mcp.run(transport='stdio')  # Claude Desktop과 표준 입출력으로 대화
