// 15.8 출장 쪽에서 신청서 찾기: 화살표 방향을 <-[:FOR_TRIP]- 로 씁니다
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (t:OntoEntity {id: 'T-101', snapshot: m.snapshot})<-[:FOR_TRIP]-(q:OntoEntity)
RETURN t.id AS 출장, q.id AS 신청서;
