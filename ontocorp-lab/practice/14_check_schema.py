"""14.6 Protégé에서 직접 저장한 OWL 설계도의 필수 항목을 확인합니다."""
import sys

from app.services.ontology_schema import (
    CLASSES, DATA_PROPERTIES, OBJECT_PROPERTIES, load_reader_schema,
)

try:
    graph = load_reader_schema()
except ValueError as exc:
    print('[확인 필요]', exc)
    sys.exit(1)

print('[통과] OWL 설계도: workspace/ontology/ontocorp-schema.ttl')
print(f'[통과] 필요한 클래스 {len(CLASSES)}개, 관계 속성 {len(OBJECT_PROPERTIES)}개, '
      f'데이터 속성 {len(DATA_PROPERTIES)}개')
print('[통과] 국내출장(DomesticTrip)은 출장(BusinessTrip)의 하위 클래스')
print(f'설계도의 전체 트리플: {len(graph)}개 (작성한 이름표·선언에 따라 달라질 수 있습니다)')
