from __future__ import annotations
import csv,hashlib,re,shutil
from pathlib import Path
from docx import Document
from rdflib import Graph,Namespace,Literal,RDF,RDFS,OWL,XSD,URIRef
from pyshacl import validate
from app import config
from app.services.ontology_schema import load_reader_schema

OC=Namespace(config.ONTO_NS); ID=Namespace(config.DATA_NS)
RAW=config.DATA_DIR/'legacy'; REF=config.DATA_DIR/'ontology'; DOC=config.DATA_DIR/'docs'/'OntoCorp_출장내부규정.docx'
FILES=['employees.csv','departments.csv','positions.csv','trips.csv','requests.csv','approvals.csv']

def rows(filename):
    with (RAW/filename).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def bind(g):
    g.bind('oc',OC);g.bind('id',ID);g.bind('rdf',RDF);g.bind('rdfs',RDFS);g.bind('owl',OWL);g.bind('xsd',XSD)
    return g

def article_paragraph(article_no,number):
    d=Document(DOC);active=False
    for para in d.paragraphs:
        t=para.text.strip()
        if re.match(rf'^제{article_no}조(?:\s|$)',t):active=True;continue
        if active and re.match(r'^제\d+조(?:\s|$)',t):break
        if active and t.startswith(number):return t
    raise ValueError(f'첨부 규정에서 제{article_no}조 {number}항을 찾지 못했습니다.')

def make_graphs():
    schema=bind(Graph());data=bind(Graph())
    ontology=URIRef('https://example.org/ontocorp/schema')
    schema.add((ontology,RDF.type,OWL.Ontology))
    class_names={'Employee':'직원','Department':'부서','Position':'직급','BusinessTrip':'출장','DomesticTrip':'국내출장','Destination':'목적지','TravelRequest':'출장신청서','Approval':'승인기록','TravelPolicy':'출장 내규','RegulationClause':'규정 조항','RateStandard':'숙박비 기준'}
    for code,label in class_names.items():
        schema.add((OC[code],RDF.type,OWL.Class));schema.add((OC[code],RDFS.label,Literal(label,lang='ko')))
    schema.add((OC.DomesticTrip,RDFS.subClassOf,OC.BusinessTrip))
    obj=['belongsTo','hasPosition','headedBy','traveler','destination','requestedBy','forTrip','hasApproval','approvedBy','appliesTo','basedOn','partOf']
    dat=['name','sourceId','startDate','endDate','status','amount','unit','clauseText','policyVersion','effectiveDateStatus','approvalDateStatus']
    for key in obj:schema.add((OC[key],RDF.type,OWL.ObjectProperty))
    for key in dat:schema.add((OC[key],RDF.type,OWL.DatatypeProperty))
    emps=rows('employees.csv');depts=rows('departments.csv');positions=rows('positions.csv');trips=rows('trips.csv');reqs=rows('requests.csv');approvals=rows('approvals.csv')
    emp_by_hr={r['hr_id']:r['person_id'] for r in emps};emp_by_approval={r['approval_person_id']:r['person_id'] for r in emps if r['approval_person_id']}
    if len(emp_by_hr)!=len(emps):raise ValueError('직원 원천번호가 중복되었습니다.')
    dept_by_source={r['dept_source_id']:r['department_id'] for r in depts};trip_by_source={r['trip_source_id']:r['trip_id'] for r in trips};req_by_source={r['request_source_id']:r['request_id'] for r in reqs}
    def node(ident,cls,name=None,source=None):
        u=ID[ident];data.add((u,RDF.type,OC[cls]))
        if name:data.add((u,OC.name,Literal(name,lang='ko')))
        if source:data.add((u,OC.sourceId,Literal(source)))
        return u
    for r in positions:node(r['position_id'],'Position',r['name'],r['position_id'])
    for r in depts:
        x=node(r['department_id'],'Department',r['name'],r['dept_source_id'])
        if r['head_hr_id']:data.add((x,OC.headedBy,ID[emp_by_hr[r['head_hr_id']]]))
    for r in emps:
        x=node(r['person_id'],'Employee',r['name'],r['hr_id'])
        if r['approval_person_id']:data.add((x,OC.sourceId,Literal(r['approval_person_id'])))
        data.add((x,OC.belongsTo,ID[dept_by_source[r['dept_source_id']]]))
        if r['position_id']:data.add((x,OC.hasPosition,ID[r['position_id']]))
    for r in trips:
        x=node(r['trip_id'],'DomesticTrip',source=r['trip_source_id'])
        place=node(r['destination_id'],'Destination',r['destination'])
        data.add((x,OC.traveler,ID[emp_by_hr[r['traveler_hr_id']]]));data.add((x,OC.destination,place))
        data.add((x,OC.startDate,Literal(r['start_date'],datatype=XSD.date)));data.add((x,OC.endDate,Literal(r['end_date'],datatype=XSD.date)))
    for r in reqs:
        x=node(r['request_id'],'TravelRequest',source=r['request_source_id'])
        data.add((x,OC.forTrip,ID[trip_by_source[r['trip_source_id']]]));data.add((x,OC.requestedBy,ID[emp_by_approval[r['requester_approval_id']]]));data.add((x,OC.status,Literal(r['status'])))
    for r in approvals:
        x=node(r['approval_id'],'Approval',source=r['approval_id']);data.add((x,OC.approvedBy,ID[emp_by_hr[r['approver_hr_id']]]));data.add((x,OC.status,Literal(r['decision'])))
        data.add((ID[req_by_source[r['request_source_id']]],OC.hasApproval,x))
    policy=node('PL-01','TravelPolicy','OntoCorp 출장 및 여비 지급 규정')
    data.add((policy,OC.policyVersion,Literal('학습용 규정 식별자 v1')))
    data.add((policy,OC.approvalDateStatus,Literal('미확인')));data.add((policy,OC.effectiveDateStatus,Literal('미확인')))
    clause_text=article_paragraph(10,'①')
    # v1.6: 출장지의 지역 구분(trips.csv region_type)마다 제10조 ①항의 금액을 읽어 기준을 만듭니다.
    amounts={}
    for region in ('서울특별시','광역시','그 밖의 지역'):
        matched=re.search(region+r'\s*([0-9,]+)원',clause_text)
        if not matched:raise ValueError(f'제10조 ①항에서 {region} 금액을 찾지 못했습니다.')
        amounts[region]=int(matched.group(1).replace(',',''))
    if '세종특별자치시와 제주특별자치도는 그 밖의 지역에 해당' not in clause_text:
        raise ValueError('제10조의 세종·제주 분류 문장을 확인할 수 없습니다.')
    clause=node('R-10-1','RegulationClause','제10조 제1항');data.add((clause,OC.partOf,policy));data.add((clause,OC.clauseText,Literal(clause_text)))
    for r in {r['destination_id']:r for r in trips}.values():
        rate=node('RATE-'+r['destination_id'][4:]+'-1N','RateStandard',r['destination']+' 1인 1박 기본상한')
        data.add((rate,OC.appliesTo,ID[r['destination_id']]));data.add((rate,OC.basedOn,clause))
        data.add((rate,OC.amount,Literal(amounts[r['region_type']],datatype=XSD.integer)));data.add((rate,OC.unit,Literal('KRW/1인/1박')))
    return schema,data

def export_to(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    # 스키마는 독자가 작성한 원본을 읽기만 합니다. 업무 데이터는 관리자 기준 구현으로 별도 생성합니다.
    schema=load_reader_schema(directory/'ontocorp-schema.ttl')
    _,data=make_graphs();both=bind(Graph());both+=schema;both+=data
    data.serialize(directory/'ontocorp-data.ttl',format='turtle');both.serialize(directory/'ontocorp-protege.ttl',format='turtle')
    if not (directory/'shapes.ttl').exists():shutil.copy2(REF/'shapes.ttl',directory/'shapes.ttl')
    return {'schema_triples':len(schema),'data_triples':len(data),'total_triples':len(both),'file':'workspace/ontology/ontocorp-protege.ttl','source_files':FILES}

def ensure_workspace():
    # Starting the application prepares directories and shapes only.  The
    # reader explicitly converts the six CSV files to create the RDF data.
    config.ONTO_DIR.mkdir(parents=True,exist_ok=True)
    if not (config.ONTO_DIR/'shapes.ttl').exists():shutil.copy2(REF/'shapes.ttl',config.ONTO_DIR/'shapes.ttl')

def workspace_graph():
    ensure_workspace();path=config.ONTO_DIR/'ontocorp-protege.ttl'
    if not path.exists():
        raise ValueError('먼저 관리자 화면 03에서 6개 CSV를 RDF로 변환하세요.')
    g=bind(Graph());g.parse(path,format='turtle');return g

def inspect_shacl():
    g=workspace_graph();shape=Graph().parse(config.ONTO_DIR/'shapes.ttl',format='turtle')
    ok,report,txt=validate(g,shacl_graph=shape,inference='none');return {'conforms':bool(ok),'report':str(txt)}

SPARQL='''PREFIX oc: <https://example.org/ontocorp/schema#>
PREFIX id: <https://example.org/ontocorp/>
SELECT ?request ?trip ?person ?name ?department ?deptName ?destination ?start ?end ?status WHERE {
  BIND(id:Q-101 AS ?request)
  ?request oc:forTrip ?trip ; oc:requestedBy ?person ; oc:status ?status .
  ?person oc:name ?name ; oc:belongsTo ?department .
  ?department oc:name ?deptName .
  ?trip oc:traveler ?person ; oc:destination ?place ; oc:startDate ?start ; oc:endDate ?end .
  ?place oc:name ?destination .
}'''
def run_sparql():
    g=workspace_graph();result=g.query(SPARQL)
    return {'query':SPARQL,'rows':[dict(zip((str(v) for v in result.vars),(str(x) if x is not None else None for x in row))) for row in result]}
