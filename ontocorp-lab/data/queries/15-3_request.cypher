// 15.3 활성 스냅샷에서 신청서 Q-101 찾기
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (q:OntoEntity {id: 'Q-101', snapshot: m.snapshot})
RETURN q.id AS 신청서, q.status AS 상태, q.source_ids AS 원천번호;
