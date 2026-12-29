# 17.3 14장에서 직접 만든 Turtle(백업본)과 관리자 화면이 다시 만든 Turtle이 같은 그래프인지 비교합니다.
from pathlib import Path

from rdflib import Graph
from rdflib.compare import graph_diff, isomorphic, to_isomorphic

backups = sorted(Path('workspace/ontology/backups').glob('*_ontocorp-protege.ttl'))
if not backups:
    raise SystemExit('비교할 백업이 없습니다. 14장을 완료한 후 관리자 화면 03에서 CSV 변환을 실행하세요.')
mine = Graph().parse(backups[-1], format='turtle')      # 가장 최근 변환 직전 백업
ref = Graph().parse('workspace/ontology/ontocorp-protege.ttl', format='turtle')

print('변환 직전 파일:', backups[-1].name, len(mine), '트리플')
print('기준 구현 파일: ontocorp-protege.ttl', len(ref), '트리플')
print('같은 그래프인가:', isomorphic(mine, ref))
if not isomorphic(mine, ref):
    _, only_mine, only_ref = graph_diff(to_isomorphic(mine), to_isomorphic(ref))
    for t in list(only_mine)[:10]:
        print('  내 파일에만:', t)
    for t in list(only_ref)[:10]:
        print('  기준에만  :', t)
