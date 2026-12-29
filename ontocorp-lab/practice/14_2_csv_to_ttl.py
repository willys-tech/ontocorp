# 14.7 독자가 만든 OWL 설계도에 CSV와 규정에서 읽은 사실을 결합합니다.
import csv
import re
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from rdflib import OWL, RDF, RDFS, XSD, Graph, Literal, Namespace
from app.services.ontology_schema import load_reader_schema

OC = Namespace('https://example.org/ontocorp/schema#')   # 클래스·속성(스키마)
ID = Namespace('https://example.org/ontocorp/')          # 개체(공통 식별자)
RAW = Path('data/legacy')
OUT = Path('workspace/ontology')


def new_graph():
    g = Graph()
    for p, ns in (('oc', OC), ('id', ID), ('rdf', RDF), ('rdfs', RDFS), ('owl', OWL), ('xsd', XSD)):
        g.bind(p, ns)
    return g


def rows(name):
    with (RAW / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


# ---- 1. 독자가 Protégé에서 저장한 설계도를 읽고 필수 항목 확인 ---------------
# 이 파일은 생성하거나 덮어쓰지 않습니다.
try:
    schema = load_reader_schema(OUT / 'ontocorp-schema.ttl')
except ValueError as exc:
    raise SystemExit(f'[확인 필요] {exc}') from exc

# ---- 2. 원천 번호 → 공통 식별자 대응표 -------------------------------------
emps, depts, positions = rows('employees.csv'), rows('departments.csv'), rows('positions.csv')
trips, reqs, approvals = rows('trips.csv'), rows('requests.csv'), rows('approvals.csv')
emp_by_hr = {r['hr_id']: r['person_id'] for r in emps}                       # E007 → P-101
emp_by_approval = {r['approval_person_id']: r['person_id']
                   for r in emps if r['approval_person_id']}                 # 007 → P-101
dept_by_source = {r['dept_source_id']: r['department_id'] for r in depts}    # D010 → D-101
trip_by_source = {r['trip_source_id']: r['trip_id'] for r in trips}         # T004 → T-101
req_by_source = {r['request_source_id']: r['request_id'] for r in reqs}      # TR004 → Q-101

# ---- 3. 개체와 관계 ---------------------------------------------------------
data = new_graph()


def node(ident, cls, name=None, source=None):
    u = ID[ident]
    data.add((u, RDF.type, OC[cls]))
    if name:
        data.add((u, OC.name, Literal(name, lang='ko')))
    if source:
        data.add((u, OC.sourceId, Literal(source)))       # 원천 번호를 지우지 않고 남김
    return u


for r in positions:
    node(r['position_id'], 'Position', r['name'], r['position_id'])
for r in depts:
    d = node(r['department_id'], 'Department', r['name'], r['dept_source_id'])
    if r['head_hr_id']:
        data.add((d, OC.headedBy, ID[emp_by_hr[r['head_hr_id']]]))
for r in emps:
    e = node(r['person_id'], 'Employee', r['name'], r['hr_id'])
    if r['approval_person_id']:
        data.add((e, OC.sourceId, Literal(r['approval_person_id'])))
    data.add((e, OC.belongsTo, ID[dept_by_source[r['dept_source_id']]]))
    if r['position_id']:
        data.add((e, OC.hasPosition, ID[r['position_id']]))
for r in trips:
    t = node(r['trip_id'], 'DomesticTrip', source=r['trip_source_id'])
    place = node(r['destination_id'], 'Destination', r['destination'])
    data.add((t, OC.traveler, ID[emp_by_hr[r['traveler_hr_id']]]))
    data.add((t, OC.destination, place))
    data.add((t, OC.startDate, Literal(r['start_date'], datatype=XSD.date)))
    data.add((t, OC.endDate, Literal(r['end_date'], datatype=XSD.date)))
for r in reqs:
    q = node(r['request_id'], 'TravelRequest', source=r['request_source_id'])
    data.add((q, OC.forTrip, ID[trip_by_source[r['trip_source_id']]]))
    data.add((q, OC.requestedBy, ID[emp_by_approval[r['requester_approval_id']]]))
    data.add((q, OC.status, Literal(r['status'])))
for r in approvals:
    a = node(r['approval_id'], 'Approval', source=r['approval_id'])
    data.add((a, OC.approvedBy, ID[emp_by_hr[r['approver_hr_id']]]))
    data.add((a, OC.status, Literal(r['decision'])))
    data.add((ID[req_by_source[r['request_source_id']]], OC.hasApproval, a))

# ---- 4. 규정 제10조 ①항에서 숙박비 기준 만들기 -----------------------------
doc = Document('data/docs/OntoCorp_출장내부규정.docx')
active, clause_text = False, None
for p in doc.paragraphs:
    t = p.text.strip()
    if re.match(r'^제10조(?:\s|$)', t):
        active = True
    elif active and t.startswith('①'):
        clause_text = t
        break
amounts = {}
for region in ('서울특별시', '광역시', '그 밖의 지역'):
    m = re.search(region + r'\s*([0-9,]+)원', clause_text)
    if not m:
        raise ValueError(f'제10조 ①항에서 {region} 금액을 찾지 못했습니다.')
    amounts[region] = int(m.group(1).replace(',', ''))
if '세종특별자치시와 제주특별자치도는 그 밖의 지역에 해당' not in clause_text:
    raise ValueError('제10조의 세종·제주 분류 문장을 확인할 수 없습니다.')

policy = node('PL-01', 'TravelPolicy', 'OntoCorp 출장 및 여비 지급 규정')
data.add((policy, OC.policyVersion, Literal('학습용 규정 식별자 v1')))
data.add((policy, OC.approvalDateStatus, Literal('미확인')))
data.add((policy, OC.effectiveDateStatus, Literal('미확인')))
clause = node('R-10-1', 'RegulationClause', '제10조 제1항')
data.add((clause, OC.partOf, policy))
data.add((clause, OC.clauseText, Literal(clause_text)))
for r in {r['destination_id']: r for r in trips}.values():      # 목적지마다 하나씩
    rate = node('RATE-' + r['destination_id'][4:] + '-1N', 'RateStandard',
                r['destination'] + ' 1인 1박 기본상한')
    data.add((rate, OC.appliesTo, ID[r['destination_id']]))
    data.add((rate, OC.basedOn, clause))
    data.add((rate, OC.amount, Literal(amounts[r['region_type']], datatype=XSD.integer)))
    data.add((rate, OC.unit, Literal('KRW/1인/1박')))

# ---- 5. 파일로 저장 ---------------------------------------------------------
both = new_graph()
both += schema
both += data
OUT.mkdir(parents=True, exist_ok=True)
backups = OUT / 'backups'
if any((OUT / name).exists() for name in ('ontocorp-data.ttl', 'ontocorp-protege.ttl')):
    backups.mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    for name in ('ontocorp-data.ttl', 'ontocorp-protege.ttl'):
        if (OUT / name).exists():
            shutil.copy2(OUT / name, backups / (stamp + '_' + name))
if not (OUT / 'shapes.ttl').exists():
    shutil.copy2('data/ontology/shapes.ttl', OUT / 'shapes.ttl')
data.serialize(OUT / 'ontocorp-data.ttl', format='turtle')
both.serialize(OUT / 'ontocorp-protege.ttl', format='turtle')
print('설계도: workspace/ontology/ontocorp-schema.ttl (Protégé에서 작성, 그대로 유지)')
print('스키마 트리플:', len(schema), '/ 데이터 트리플:', len(data), '/ 합계:', len(both))
print('제10조 금액:', ', '.join(f'{region} {won}' for region, won in amounts.items()))
