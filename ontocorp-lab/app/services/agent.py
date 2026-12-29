"""Fixed local agent workflow: graph + semantic retrieval + an MCP call, with source trace."""
import json,os,sys,uuid
from datetime import datetime,timezone
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from app.services import neo

def persist_lodging(result):
    if result.get('status')!='OK':return {'saved':False,'reason':'조회에 성공한 결과만 저장합니다.'}
    items=result.get('items',[])
    if not isinstance(items,list):return {'saved':False,'reason':'응답 형식이 올바르지 않습니다.'}
    run_id=uuid.uuid4().hex
    fetched=result.get('queried_at') or datetime.now(timezone.utc).isoformat()
    normalized=[{'external_id':str(x.get('id','')),'name':str(x.get('name','')),'address':str(x.get('address',''))} for x in items if isinstance(x,dict) and x.get('id')]
    if len(normalized)!=len(items):return {'saved':False,'reason':'시설 식별자가 없는 항목이 있어 저장하지 않았습니다.'}
    with neo.driver() as d,d.session(database='neo4j') as s:
        def write(tx):
            tx.run("CREATE (r:ExternalRun {id:$id,source:$source,area:$area,fetched_at:$fetched,count:$count,status:'OK'})",id=run_id,source=result.get('source','TourAPI'),area=result.get('area','제주'),fetched=fetched,count=len(normalized)).consume()
            tx.run("MATCH (r:ExternalRun {id:$id}) UNWIND $rows AS row CREATE (o:ExternalObservation {run_id:$id,external_id:row.external_id,name:row.name,address:row.address,source:r.source,fetched_at:r.fetched_at}) CREATE (r)-[:HAS_OBSERVATION]->(o)",id=run_id,rows=normalized).consume()
            tx.run("MERGE (f:ExternalFeed {id:'tourapi-jeju'}) SET f.latest_success=$id, f.fetched_at=$fetched",id=run_id,fetched=fetched).consume()
        s.execute_write(write)
    return {'saved':True,'count':len(normalized),'run_id':run_id,'fetched_at':fetched}

def latest_lodging():
    try:
        with neo.driver() as d,d.session(database='neo4j') as s:
            r=s.run("MATCH (f:ExternalFeed {id:'tourapi-jeju'}) RETURN f.latest_success AS id,f.fetched_at AS fetched_at").single()
            return dict(r) if r else None
    except Exception:return None

async def run_agent():
    trace=[]
    graph=neo.graph_lookup('lodging')
    trace.append({'step':'1. 온톨로지 그래프 조회','result':graph})
    vec=neo.vector_search('제주특별자치도 국내 출장 숙박비 1인 1박 상한')
    trace.append({'step':'2. 내규 벡터 검색','result':vec})
    server=StdioServerParameters(command=sys.executable,args=['-m','app.mcp_server'],env=dict(os.environ))
    async with stdio_client(server) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            tools=await session.list_tools()
            names=[t.name for t in tools.tools]
            if 'search_lodging' not in names:raise ValueError('MCP 숙박정보 도구를 찾지 못했습니다.')
            response=await session.call_tool('search_lodging',{'area':'제주'})
            if response.isError:raise ValueError('MCP 도구 호출에 실패했습니다.')
            blocks=[x.text for x in response.content if getattr(x,'text',None)]
            if not blocks:raise ValueError('MCP 응답이 비어 있습니다.')
            lodging=json.loads(blocks[0])
    trace.append({'step':'3. MCP 숙박정보 호출','result':lodging})
    saved=persist_lodging(lodging)
    trace.append({'step':'4. 조회 성공 시 결과 저장','result':saved})
    if saved.get('saved'):
        summary=f"제주 숙박정보 {saved['count']}건을 새로 조회해 저장했습니다. {graph['summary']} 실제 요금과 규정 시행일은 별도 확인이 필요합니다."
    else:
        summary='숙박정보를 현행화하지 못했습니다. 실패 원인을 확인하세요. 기존에 성공한 기록은 유지됩니다.'
    return {'question':'T-101 제주 출장의 규정과 최신 숙박정보를 확인해 주세요.','summary':summary,'trace':trace,'last_success':latest_lodging(), 'mode':'소형 임베딩 검색과 사전 정의 단계로 동작하는 비생성형 실습 에이전트'}
