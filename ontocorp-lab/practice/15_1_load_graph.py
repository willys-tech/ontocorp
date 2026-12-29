# 15.1 14장의 Turtle을 Neo4j의 OntoEntity 그래프로 적재하고, 규정 조항을 13장의 원문 검색 단위와 잇습니다.
#   적재 직전에 14.9와 같은 SHACL 검사를 한 번 더 하여, 통과한 파일만 적재합니다.
#   사용법: python practice/15_1_load_graph.py [ttl파일]   (기본: workspace/ontology/ontocorp-protege.ttl)
import hashlib
import os
import sys
from collections import defaultdict
from pathlib import Path

from neo4j import GraphDatabase
from pyshacl import validate
from rdflib import RDF, Graph, Literal

TTL = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('workspace/ontology/ontocorp-protege.ttl')
SHAPES = Path('workspace/ontology/shapes.ttl')
OC, ID = 'https://example.org/ontocorp/schema#', 'https://example.org/ontocorp/'
REL = {'belongsTo': 'BELONGS_TO', 'hasPosition': 'HAS_POSITION', 'headedBy': 'HEADED_BY',
       'traveler': 'TRAVELER', 'destination': 'DESTINATION', 'requestedBy': 'REQUESTED_BY',
       'forTrip': 'FOR_TRIP', 'hasApproval': 'HAS_APPROVAL', 'approvedBy': 'APPROVED_BY',
       'appliesTo': 'APPLIES_TO', 'basedOn': 'BASED_ON', 'partOf': 'PART_OF'}
PROPS = {'name': 'name', 'startDate': 'start_date', 'endDate': 'end_date', 'status': 'status',
         'amount': 'amount', 'unit': 'unit', 'clauseText': 'clause_text',
         'effectiveDateStatus': 'effective_date_status'}

g = Graph()
g.parse(TTL, format='turtle')

# 1단계 관문: SHACL 검사를 통과하지 못하면 적재하지 않습니다.
conforms, _, report = validate(g, shacl_graph=Graph().parse(SHAPES, format='turtle'))
if not conforms:
    print('SHACL 검사 실패:', TTL.as_posix(), '파일은 적재하지 않습니다.')
    for line in report.splitlines():
        if line.strip().startswith(('Focus Node', 'Result Path', 'Message')):
            print('  ' + line.strip())
    sys.exit(1)
print('SHACL 검사 통과:', TTL.as_posix())

# 2단계 적재: 주어 하나 = 노드 하나, 관계 술어 하나 = 화살표 하나
snapshot = hashlib.sha256(TTL.read_bytes()).hexdigest()       # 이번 적재본의 이름표

nodes, edges = {}, defaultdict(list)
for s, p, o in g:
    s, p = str(s), str(p)
    if not s.startswith(ID) or s.startswith(OC) or s == OC.rstrip('#'):
        continue                                               # 스키마는 건너뛰고 개체만
    n = nodes.setdefault(s, {'key': snapshot + '|' + s, 'iri': s, 'id': s[len(ID):],
                             'snapshot': snapshot, 'kind': 'Resource', 'source_ids': []})
    local = p[len(OC):] if p.startswith(OC) else None
    if p == str(RDF.type) and str(o).startswith(OC):
        n['kind'] = str(o)[len(OC):]                           # 클래스 이름 → kind
    elif local == 'sourceId':
        n['source_ids'].append(str(o))                         # 원천 번호 목록
    elif local in PROPS and isinstance(o, Literal):
        n[PROPS[local]] = str(o)                               # 값 속성
    elif local in REL:
        edges[REL[local]].append({'from': s, 'to': str(o)})    # 관계

driver = GraphDatabase.driver(os.environ['NEO4J_URI'],
                              auth=('neo4j', os.environ['LAB_NEO4J_PASSWORD']))
with driver, driver.session(database='neo4j') as session:
    session.run('CREATE CONSTRAINT entity_key IF NOT EXISTS '
                'FOR (n:OntoEntity) REQUIRE n.key IS UNIQUE').consume()
    session.run('UNWIND $rows AS row MERGE (n:OntoEntity {key: row.key}) SET n += row',
                rows=list(nodes.values())).consume()
    for rel, rs in edges.items():                              # 관계 유형마다 한 번씩
        session.run('UNWIND $rows AS row '
                    'MATCH (a:OntoEntity {key: $snap + "|" + row.from}) '
                    'MATCH (b:OntoEntity {key: $snap + "|" + row.to}) '
                    f'MERGE (a)-[:{rel}]->(b)', rows=rs, snap=snapshot).consume()
    session.run("MERGE (m:LabMeta {id: 'graph_active'}) SET m.snapshot = $snap",
                snap=snapshot).consume()
    # 3단계 원문 연결(15.5): 조항 개체의 원문(clause_text)과 글자가 같은 13장 검색 단위(RuleChunk)를 잇습니다.
    linked = session.run("MATCH (c:OntoEntity {kind: 'RegulationClause', snapshot: $snap}) "
                         "MATCH (t:RuleChunk {active: true}) WHERE t.text = c.clause_text "
                         "MERGE (c)-[:HAS_TEXT]->(t) RETURN count(*) AS n", snap=snapshot).single()['n']

print('업무 개체:', len(nodes), '/ 관계:', sum(map(len, edges.values())), '/ 스냅샷:', snapshot[:12])
print(f'규정 원문 연결(HAS_TEXT): {linked}' + ('' if linked else
      '  → 13장의 검색 단위(RuleChunk)가 있는지 확인한 뒤 다시 적재하세요.'))
