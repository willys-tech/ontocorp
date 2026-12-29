import re,shutil
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app import config
from app.services import neo,rdf_pipeline as rdf
from app.services.agent import run_agent

class UTF8JSON(JSONResponse):
    # v1.5: Windows PowerShell 5.1의 Invoke-RestMethod가 한글을 깨뜨리지 않도록 문자 집합을 명시합니다.
    media_type='application/json; charset=utf-8'

rdf.ensure_workspace()
app=FastAPI(title='온토코프 관리자 v3.0',default_response_class=UTF8JSON)
@app.exception_handler(HTTPException)
async def http_error(request,exc):return UTF8JSON({'detail':exc.detail},status_code=exc.status_code)
app.mount('/static',StaticFiles(directory=Path(__file__).parent/'static'),name='static')
@app.get('/')
@app.get('/lab')
def home():return FileResponse(Path(__file__).parent/'static'/'index.html')
def safe(fn):
    try:return fn()
    except Exception as e:raise HTTPException(400,str(e)[:500])
@app.get('/api/neo/status')
def status():return neo.status()
@app.post('/api/rules/extract')
def extract():return safe(neo.extract_rules)
@app.get('/api/rules/preview')
def preview():
    rows=neo.rule_chunks(); selected=[r for r in rows if '제10조' in r['section']][:2]
    return {'count':len(rows),'sample':selected}
@app.post('/api/rules/embed')
def embed():return safe(neo.make_vectors)
@app.post('/api/rules/load')
def load_vectors():return safe(neo.load_vectors)
@app.post('/api/rules/index')
def index():return safe(neo.create_index)
@app.get('/api/rdf/files')
def files():return {'files':rdf.FILES,'ttl':'workspace/ontology/ontocorp-protege.ttl','shapes':'workspace/ontology/shapes.ttl','query':rdf.SPARQL}
@app.post('/api/rdf/convert')
def convert():
    def operation():
        rdf.load_reader_schema(config.ONTO_DIR/'ontocorp-schema.ttl')
        backups=config.ONTO_DIR/'backups';backups.mkdir(exist_ok=True)
        stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        for name in ('ontocorp-protege.ttl','ontocorp-data.ttl','ontocorp-schema.ttl','shapes.ttl'):
            src=config.ONTO_DIR/name
            if src.exists():shutil.copy2(src,backups/(stamp+'_'+name))
        result=rdf.export_to(config.ONTO_DIR);result['backup_directory']='workspace/ontology/backups';return result
    return safe(operation)
@app.get('/api/rdf/shacl')
def shacl():return safe(rdf.inspect_shacl)
@app.get('/api/rdf/shacl-demo')
def shacl_demo():
    def operation():
        from pyshacl import validate
        from rdflib import Graph
        g=rdf.workspace_graph();g.remove((rdf.ID['Q-101'],rdf.OC.requestedBy,None))
        shapes=Graph().parse(config.ONTO_DIR/'shapes.ttl',format='turtle')
        ok,_,report=validate(g,shacl_graph=shapes,inference='none')
        return {'conforms':bool(ok),'report':str(report),'note':'검사용 메모리 사본만 변경했으며 원본 파일은 유지됩니다.'}
    return safe(operation)
class Query(BaseModel):query:str=''
@app.post('/api/rdf/sparql')
def sparql(body:Query):
    def operation():
        query=body.query.strip() or rdf.SPARQL
        if re.search(r'(?i)\b(service|load|insert|delete|clear|drop|create|add|move|copy)\b',query):raise ValueError('읽기 전용 SELECT/ASK 질의만 허용됩니다.')
        result=rdf.workspace_graph().query(query)
        if result.type=='ASK':return {'type':'ASK','result':bool(result.askAnswer)}
        if result.type!='SELECT':raise ValueError('SELECT 또는 ASK만 사용할 수 있습니다.')
        return {'type':'SELECT','rows':[dict(zip((str(v) for v in result.vars),(str(x) if x is not None else None for x in row))) for row in result]}
    return safe(operation)
@app.post('/api/graph/sync')
def graph_sync():return safe(neo.sync_graph)
@app.get('/api/compare')
def compare(scenario:str='lodging'):
    if scenario not in neo.SCENARIOS:raise HTTPException(400,'질문을 선택하세요.')
    return safe(lambda:{'question':neo.SCENARIOS[scenario],'vector':neo.vector_search(neo.SCENARIOS[scenario]),'graph':neo.graph_lookup(scenario)})
@app.post('/api/agent/run')
async def agent():
    try:return await run_agent()
    except Exception as e:raise HTTPException(503,'에이전트 실행 오류: '+str(e)[:350])
@app.get('/api/rdf/file')
def download():
    path=config.ONTO_DIR/'ontocorp-protege.ttl'
    if not path.exists():raise HTTPException(400,'먼저 관리자 화면 03에서 6개 CSV를 RDF로 변환하세요.')
    return FileResponse(path,filename='ontocorp-protege.ttl')
