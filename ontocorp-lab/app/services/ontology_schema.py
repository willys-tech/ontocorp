"""독자가 Protégé에서 만든 OWL 설계도의 필수 항목을 확인합니다."""
from pathlib import Path

from rdflib import Graph, Namespace, OWL, RDF, RDFS

OC = Namespace('https://example.org/ontocorp/schema#')
SCHEMA_FILE = Path('workspace/ontology/ontocorp-schema.ttl')

CLASSES = (
    'Employee', 'Department', 'Position', 'BusinessTrip', 'DomesticTrip',
    'Destination', 'TravelRequest', 'Approval', 'TravelPolicy',
    'RegulationClause', 'RateStandard',
)
OBJECT_PROPERTIES = (
    'belongsTo', 'hasPosition', 'headedBy', 'traveler', 'destination',
    'requestedBy', 'forTrip', 'hasApproval', 'approvedBy', 'appliesTo',
    'basedOn', 'partOf',
)
DATA_PROPERTIES = (
    'name', 'sourceId', 'startDate', 'endDate', 'status', 'amount', 'unit',
    'clauseText', 'policyVersion', 'effectiveDateStatus', 'approvalDateStatus',
)


def missing_terms(graph):
    missing = []
    for title, names, kind in (
        ('클래스', CLASSES, OWL.Class),
        ('관계 속성', OBJECT_PROPERTIES, OWL.ObjectProperty),
        ('데이터 속성', DATA_PROPERTIES, OWL.DatatypeProperty),
    ):
        absent = [name for name in names if (OC[name], RDF.type, kind) not in graph]
        if absent:
            missing.append(f"{title}: {', '.join(absent)}")
    if (OC.DomesticTrip, RDFS.subClassOf, OC.BusinessTrip) not in graph:
        missing.append('클래스 계층: DomesticTrip이 BusinessTrip의 하위인지 확인')
    return missing


def load_reader_schema(path=SCHEMA_FILE):
    path = Path(path)
    if not path.is_file():
        raise ValueError('OWL 설계도가 없습니다. 14.4~14.6에서 Protégé로 만들어 '
                         f'{path.as_posix()}에 Turtle 형식으로 저장하세요.')
    try:
        graph = Graph().parse(path, format='turtle')
    except Exception as exc:
        raise ValueError('설계도를 Turtle로 읽지 못했습니다. Protégé에서 Turtle 형식으로 '
                         f'다시 저장하세요: {path.as_posix()}') from exc
    missing = missing_terms(graph)
    if missing:
        raise ValueError('OWL 설계도의 필수 항목을 확인하세요. 이름과 대소문자, '
                         'IRI https://example.org/ontocorp/schema# 를 확인하세요. '
                         + ' / '.join(missing))
    return graph
