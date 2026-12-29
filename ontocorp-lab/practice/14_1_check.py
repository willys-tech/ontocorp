# 14.3 손으로 작성한 Turtle 파일을 읽어 트리플로 풀어 봅니다.
import sys

from rdflib import Graph, Literal

g = Graph()
g.parse(sys.argv[1], format='turtle')          # 문법이 틀리면 여기서 줄 번호와 함께 오류
print('트리플 수:', len(g))
for s, p, o in sorted(g):
    obj = repr(str(o)) if isinstance(o, Literal) else g.qname(o)
    print(g.qname(s), g.qname(p), obj)
