# 13.7 질문을 벡터로 바꿔 Neo4j의 RagQuestion 노드로 저장합니다. 검색은 Neo4j Browser에서 합니다.
import os
import sys

from neo4j import GraphDatabase

from app.services.embed import encode

question = sys.argv[1]
vector = encode([question], query=True)[0]      # 질문은 query: 로 변환

driver = GraphDatabase.driver(os.environ['NEO4J_URI'],
                              auth=('neo4j', os.environ['LAB_NEO4J_PASSWORD']))
with driver, driver.session(database='neo4j') as s:
    s.run('''MERGE (q:RagQuestion {text: $text})
             SET q.embedding = $vector, q.asked_at = datetime()''',
          text=question, vector=vector).consume()

print('질문을 저장했습니다:', question, f'({len(vector)}차원)')
