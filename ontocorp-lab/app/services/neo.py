from __future__ import annotations
import hashlib,json,os,re
from collections import defaultdict
from pathlib import Path
from neo4j import GraphDatabase
from rdflib import Literal, BNode, RDF
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table
from app import config
from app.services import rdf_pipeline as rp
from app.services.embed import encode

OC=config.ONTO_NS; ID=config.DATA_NS
CHUNKS=config.STAGING_DIR/'rule_chunks.json'; VECTORS=config.STAGING_DIR/'rule_vectors.json'
def driver():
    auth=None if os.getenv('NEO4J_AUTH_DISABLED')=='1' else ('neo4j',os.getenv('LAB_NEO4J_PASSWORD',''))
    # v1.5: 실습 출력에 섞이던 서버 알림(UnknownLabelWarning 등)을 받지 않습니다.
    return GraphDatabase.driver(os.getenv('NEO4J_URI','bolt://neo4j:7687'),auth=auth,connection_timeout=5,notifications_min_severity='OFF')

def rule_chunks():
    doc=Document(rp.DOC);rule_hash=hashlib.sha256(rp.DOC.read_bytes()).hexdigest();chapter='';section='문서 머리';items=[]
    def add(text):
        text=text.strip()
        if not text:return
        # v1.5: 별표처럼 장 제목과 절 제목이 같으면 한 번만 씁니다.
        label=(section if chapter==section else chapter+' '+section).strip()
        key=hashlib.sha256((label+'\n'+text).encode()).hexdigest()
        items.append({'id':key,'source':rp.DOC.name,'section':label,'text':text,'document_hash':rule_hash,'effective_date':'미확인','version':'학습용 규정 식별자 PL-01 v1'})
    for el in doc.element.body:
        if el.tag.endswith('}p'):
            t=Paragraph(el,doc).text.strip()
            if not t:continue
            if re.match(r'^제\d+장',t) or t=='부칙' or t.startswith('별표 '): chapter=t;section=t;continue
            if re.match(r'^제\d+조(?:\s|$)',t): section=t;continue
            add(t)
        elif el.tag.endswith('}tbl'):
            tbl=Table(el,doc)
            for i,row in enumerate(tbl.rows):
                values=[c.text.strip().replace('\n',' / ') for c in row.cells]
                if i>0:add(' | '.join(values))
    return items

def extract_rules():
    items=rule_chunks();CHUNKS.write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
    if VECTORS.exists():VECTORS.unlink()
    return {'source':rp.DOC.name,'sections':len(items),'sha256':items[0]['document_hash'] if items else None,'output':'workspace/staging/rule_chunks.json','notice':'승인일·시행일은 원문에 날짜가 적혀 있지 않습니다.'}

def make_vectors():
    if not CHUNKS.exists():raise ValueError('먼저 규정 가져오기·조항 분리를 실행하세요.')
    rows=json.loads(CHUNKS.read_text(encoding='utf-8'))
    if not rows:raise ValueError('벡터로 바꿀 조항이 없습니다.')
    vec=[]
    for offset in range(0,len(rows),6):vec.extend(encode([x['section']+'\n'+x['text'] for x in rows[offset:offset+6]]))
    for r,v in zip(rows,vec):r['embedding']=v
    VECTORS.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    return {'vectors':len(rows),'dimensions':len(vec[0]),'output':'workspace/staging/rule_vectors.json','model':'multilingual-e5-small ONNX'}

def load_vectors():
    if not VECTORS.exists():raise ValueError('먼저 조항을 벡터로 변환하세요.')
    rows=json.loads(VECTORS.read_text(encoding='utf-8'));batch=rows[0]['document_hash']
    with driver() as d,d.session(database='neo4j') as s:
        s.run('CREATE CONSTRAINT rule_chunk_id IF NOT EXISTS FOR (n:RuleChunk) REQUIRE n.id IS UNIQUE').consume()
        def write(tx):
            for i in range(0,len(rows),50):tx.run('UNWIND $rows AS row MERGE (n:RuleChunk {id:row.id}) SET n += row, n.batch=$batch, n.active=true',rows=rows[i:i+50],batch=batch).consume()
            tx.run('MATCH (n:RuleChunk) WHERE n.batch <> $batch SET n.active=false',batch=batch).consume()
        s.execute_write(write)
    return {'stored':len(rows),'next':'벡터 인덱스 생성'}

def create_index():
    with driver() as d,d.session(database='neo4j') as s:
        n=s.run('MATCH (r:RuleChunk {active:true}) RETURN count(r) AS n').single()['n']
        if not n:raise ValueError('먼저 Neo4j에 벡터를 적재하세요.')
        s.run("CREATE VECTOR INDEX rule_vector IF NOT EXISTS FOR (c:RuleChunk) ON (c.embedding) OPTIONS {indexConfig:{`vector.dimensions`:384,`vector.similarity_function`:'cosine'}}").consume()
        s.run('CALL db.awaitIndexes(120)').consume()
        row=s.run("SHOW VECTOR INDEXES YIELD name,state WHERE name='rule_vector' RETURN name,state").single()
        return dict(row)

def status():
    try:
        with driver() as d,d.session(database='neo4j') as s:
            d.verify_connectivity()
            n=s.run('MATCH (n:RuleChunk {active:true}) RETURN count(n) AS n').single()['n']
            idx=s.run("SHOW VECTOR INDEXES YIELD name,state WHERE name='rule_vector' RETURN state").single()
            meta=s.run("MATCH (m:LabMeta {id:'graph_active'}) RETURN m.snapshot AS snap").single()
            return {'connected':True,'chunks':n,'index':idx['state'] if idx else '없음','snapshot':meta['snap'][:12] if meta else None}
    except Exception as e:return {'connected':False,'message':str(e)[:200]}

def rnode(t):
    if isinstance(t,Literal):
        p=json.dumps([str(t),t.language,str(t.datatype or '')],ensure_ascii=False)
        return {'key':'L:'+hashlib.sha256(p.encode()).hexdigest(),'kind':'literal','value':str(t),'iri':'','language':t.language or '','datatype':str(t.datatype or '')}
    if isinstance(t,BNode):return {'key':'B:'+str(t),'kind':'blank','iri':'_:'+str(t),'value':'','language':'','datatype':''}
    return {'key':'U:'+str(t),'kind':'iri','iri':str(t),'value':'','language':'','datatype':''}

REL={'belongsTo':'BELONGS_TO','hasPosition':'HAS_POSITION','headedBy':'HEADED_BY','traveler':'TRAVELER','destination':'DESTINATION','requestedBy':'REQUESTED_BY','forTrip':'FOR_TRIP','hasApproval':'HAS_APPROVAL','approvedBy':'APPROVED_BY','appliesTo':'APPLIES_TO','basedOn':'BASED_ON','partOf':'PART_OF'}
LITERAL_KEYS={'name':'name','sourceId':'source_ids','startDate':'start_date','endDate':'end_date','status':'status','amount':'amount','unit':'unit','clauseText':'clause_text','effectiveDateStatus':'effective_date_status','approvalDateStatus':'approval_date_status'}

def sync_graph():
    # v2.0: 15.1의 실습 스크립트와 같이 SHACL 검사를 통과한 Turtle만 반영합니다.
    chk=rp.inspect_shacl()
    if not chk['conforms']:raise ValueError('SHACL 검사를 통과하지 못해 Neo4j에 반영하지 않았습니다. [SHACL 검사] 결과를 먼저 확인하세요.')
    g=rp.workspace_graph(); triples=sorted(((str(s),str(p),str(o),s,p,o) for s,p,o in g),key=lambda x:x[:3])
    raw=[{'s':rnode(s),'p':str(p),'o':rnode(o)} for _,__,___,s,p,o in triples]
    snapshot=hashlib.sha256(json.dumps(raw,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    nodes={};edges=defaultdict(list)
    for s,p,o in g:
        ss=str(s);ps=str(p);os_=str(o)
        if not ss.startswith(ID) or ss.startswith(OC):continue
        if '#' in ss[len(ID):]:continue
        # v1.5: 온톨로지 자체의 IRI(https://example.org/ontocorp/schema)는 업무 개체가 아닙니다.
        if ss==OC.rstrip('#'):continue
        if s not in nodes:nodes[s]={'iri':ss,'id':ss[len(ID):],'snapshot':snapshot,'kind':'Resource'}
        n=nodes[s]
        if p==RDF.type and os_.startswith(OC):n['kind']=os_[len(OC):]
        if ps.startswith(OC) and isinstance(o,Literal):
            name=LITERAL_KEYS.get(ps[len(OC):])
            if name=='source_ids':n.setdefault('source_ids',[]).append(str(o))
            elif name:n[name]=str(o)
        if ps.startswith(OC) and ps[len(OC):] in REL and os_.startswith(ID) and not os_.startswith(OC):
            edges[REL[ps[len(OC):]]].append({'from':ss,'to':os_})
    for node in nodes.values():node['key']=snapshot+'|'+node['iri']
    with driver() as d,d.session(database='neo4j') as s:
        s.run('CREATE CONSTRAINT rdfnode_key IF NOT EXISTS FOR (n:RDFNode) REQUIRE n.key IS UNIQUE').consume()
        s.run('CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (n:OntoEntity) REQUIRE n.key IS UNIQUE').consume()
        def write(tx):
            for i in range(0,len(raw),400):tx.run('''UNWIND $rows AS row
                MERGE (a:RDFNode {key:row.s.key}) SET a += row.s
                MERGE (b:RDFNode {key:row.o.key}) SET b += row.o
                MERGE (a)-[:RDF_REL {predicate:row.p,snapshot:$snapshot}]->(b)''',rows=raw[i:i+400],snapshot=snapshot).consume()
            tx.run('UNWIND $rows AS row MERGE (n:OntoEntity {key:row.key}) SET n += row',rows=list(nodes.values())).consume()
            for rel,rs in edges.items():
                query="UNWIND $rows AS row MATCH (a:OntoEntity {key:$snapshot+'|'+row.from}) MATCH (b:OntoEntity {key:$snapshot+'|'+row.to}) MERGE (a)-[:"+rel+"]->(b)"
                tx.run(query,rows=rs,snapshot=snapshot).consume()
            tx.run("MERGE (m:LabMeta {id:'graph_active'}) SET m.snapshot=$snapshot",snapshot=snapshot).consume()
        s.execute_write(write)
        # v3.5: 15.1과 같이 조항 개체를 원문이 같은 13장 검색 단위(RuleChunk)와 잇습니다.
        linked=s.run("MATCH (c:OntoEntity {kind:'RegulationClause',snapshot:$snapshot}) MATCH (t:RuleChunk {active:true}) WHERE t.text=c.clause_text MERGE (c)-[:HAS_TEXT]->(t) RETURN count(*) AS n",snapshot=snapshot).single()['n']
    return {'triples':len(raw),'entities':len(nodes),'relations':sum(map(len,edges.values())),'text_links':linked,'snapshot':snapshot[:12]}

def active_snapshot(session):
    rec=session.run("MATCH (m:LabMeta {id:'graph_active'}) RETURN m.snapshot AS snapshot").single()
    if not rec:raise ValueError('먼저 Neo4j에 RDF 그래프를 반영하세요.')
    return rec['snapshot']

def graph_lookup(mode):
    with driver() as d,d.session(database='neo4j') as s:
        snap=active_snapshot(s)
        if mode=='lodging':
            rows=s.run('''MATCH (t:OntoEntity {snapshot:$snap,id:'T-101'})-[:TRAVELER]->(e:OntoEntity)
            MATCH (t)-[:DESTINATION]->(place:OntoEntity)<-[:APPLIES_TO]-(rate:OntoEntity)
            MATCH (rate)-[:BASED_ON]->(clause:OntoEntity)-[:PART_OF]->(policy:OntoEntity)
            RETURN t.id AS trip,t.start_date AS start,t.end_date AS end,e.id AS employee,e.name AS name,
                place.id AS place_id,place.name AS destination,rate.id AS rate,rate.amount AS limit,rate.unit AS unit,
                clause.id AS clause,clause.clause_text AS clause_text,policy.id AS policy,policy.effective_date_status AS effective_date_status''',snap=snap).data()
            if len(rows)!=1:return {'summary':f'근거 경로가 {len(rows)}건입니다. 누락·중복 여부를 확인하세요.','evidence':rows}
            r=rows[0]
            return {'summary':f"{r['trip']}은 {r['destination']} 출장입니다. 내규 제10조 제1항에 적힌 제주 기본 상한은 1인 1박 {int(r['limit']):,}원입니다.",'evidence':rows,'note':'첨부 규정의 승인일·시행일은 미확인입니다. 문서에 적힌 기준을 보여 주며 실제 적용·지급은 확정하지 않습니다.'}
        rows=s.run('''MATCH (q:OntoEntity {snapshot:$snap,id:'Q-101'})-[:FOR_TRIP]->(t:OntoEntity)
        MATCH (q)-[:REQUESTED_BY]->(e:OntoEntity)-[:BELONGS_TO]->(dept:OntoEntity)
        RETURN q.id AS request,q.status AS status,t.id AS trip,e.id AS employee,e.name AS name,dept.id AS department,dept.name AS dept_name''',snap=snap).data()
        if len(rows)!=1:return {'summary':f'요청과 직원의 연결이 {len(rows)}건입니다.','evidence':rows}
        r=rows[0];return {'summary':f"{r['request']}의 기록 상태는 {r['status']}이며 {r['name']}({r['employee']})의 {r['trip']}과 연결됩니다.",'evidence':rows,'note':'표시된 상태는 원천 기록입니다. 전체 승인 근거와 시행일은 별도 확인합니다.'}

def vector_search(q):
    v=encode([q],query=True)[0]
    with driver() as d,d.session(database='neo4j') as s:
        rows=s.run("CALL db.index.vector.queryNodes('rule_vector',30,$v) YIELD node,score WHERE node.active=true RETURN node.section AS section,node.text AS text,node.source AS source,node.effective_date AS effective_date,score ORDER BY score DESC LIMIT 5",v=v).data()
    return {'summary':'의미가 비슷한 규정 구절 후보입니다. 점수는 정확도나 효력 판단이 아닙니다.','hits':rows}

SCENARIOS={'lodging':'제주특별자치도 국내 출장 숙박비 1인 1박 상한','status':'출장신청서 Q-101의 현재 승인 상태'}
