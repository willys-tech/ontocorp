# 14.10 SPARQL 질의 파일을 ontocorp-protege.ttl에 실행하고 결과를 표처럼 출력합니다.
import sys

from rdflib import Graph

g = Graph()
g.parse('workspace/ontology/ontocorp-protege.ttl', format='turtle')
query = open(sys.argv[1], encoding='utf-8').read()
result = g.query(query)
print(' | '.join(str(v) for v in result.vars))
for row in result:
    print(' | '.join('-' if x is None else str(x).replace('https://example.org/ontocorp/', 'id:')
                     for x in row))
print(f'({len(result)}행)')
