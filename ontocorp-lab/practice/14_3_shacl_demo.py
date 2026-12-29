"""14.9 메모리 사본에서 관계를 빼고 SHACL이 누락을 찾는지 확인합니다."""
from pathlib import Path
from pyshacl import validate
from rdflib import Graph, Namespace

ONTO = Path('workspace/ontology')
graph = Graph().parse(ONTO / 'ontocorp-protege.ttl', format='turtle')
shapes = Graph().parse(ONTO / 'shapes.ttl', format='turtle')
oc = Namespace('https://example.org/ontocorp/schema#')
ident = Namespace('https://example.org/ontocorp/')
graph.remove((ident['Q-101'], oc.requestedBy, None))
conforms, _, report = validate(graph, shacl_graph=shapes, inference='none')
print('Conforms:', conforms)
print(report)
print('원본 TTL 파일은 변경하지 않았습니다.')
