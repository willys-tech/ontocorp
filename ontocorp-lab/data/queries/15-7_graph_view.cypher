// 15.7 홍길동 대리 사례 주변만 그림으로 보기
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (a:OntoEntity {snapshot: m.snapshot})-[r]->(b:OntoEntity {snapshot: m.snapshot})
WHERE a.id IN ['Q-101', 'T-101', 'P-101', 'D-101', 'A004', 'RATE-JEJU-1N', 'R-10-1']
RETURN a, r, b;

// 15.7 업무 그래프 전체
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (a:OntoEntity {snapshot: m.snapshot})-[r]->(b:OntoEntity {snapshot: m.snapshot})
RETURN a, r, b;
