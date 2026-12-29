# 13.5 벡터를 Neo4j의 RuleChunk 노드로 저장합니다.
import json
import os
from pathlib import Path

from neo4j import GraphDatabase

rows = json.loads(Path('workspace/rag/vectors.json').read_text(encoding='utf-8'))
driver = GraphDatabase.driver(os.environ['NEO4J_URI'],
                              auth=('neo4j', os.environ['LAB_NEO4J_PASSWORD']))

with driver, driver.session(database='neo4j') as s:
    # 같은 id의 노드가 두 개 생기지 않도록 고유 제약을 먼저 만듭니다.
    s.run('CREATE CONSTRAINT rule_chunk_id IF NOT EXISTS '
          'FOR (n:RuleChunk) REQUIRE n.id IS UNIQUE').consume()
    # 있으면 갱신, 없으면 생성(MERGE). 원문 해시를 batch로 남깁니다.
    s.run('''UNWIND $rows AS row
             MERGE (n:RuleChunk {id: row.id})
             SET n += row, n.batch = row.document_hash, n.active = true''',
          rows=rows).consume()
    n = s.run('MATCH (n:RuleChunk {active: true}) RETURN count(n) AS n').single()['n']

print('Neo4j에 저장된 검색 단위:', n)
