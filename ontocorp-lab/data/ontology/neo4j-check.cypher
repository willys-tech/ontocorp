// 활성 스냅샷의 신청·출장·직원 연결 확인
MATCH (m:LabMeta {id:'graph_active'})
MATCH (q:OntoEntity {id:'Q-101',snapshot:m.snapshot})-[:FOR_TRIP]->(t:OntoEntity)
MATCH (q)-[:REQUESTED_BY]->(p:OntoEntity)-[:BELONGS_TO]->(d:OntoEntity)
RETURN q.id AS 신청서, q.status AS 상태, t.id AS 출장,
       p.id AS 직원, p.name AS 이름, d.name AS 부서;

// 제주 숙박 기준과 조항 확인
MATCH (m:LabMeta {id:'graph_active'})
MATCH (t:OntoEntity {id:'T-101',snapshot:m.snapshot})-[:DESTINATION]->(loc:OntoEntity)
MATCH (rate:OntoEntity)-[:APPLIES_TO]->(loc)
MATCH (rate)-[:BASED_ON]->(clause:OntoEntity)-[:PART_OF]->(policy:OntoEntity)
RETURN t.id AS 출장, loc.name AS 목적지, rate.amount AS 기본상한,
       clause.id AS 조항, policy.effective_date_status AS 시행일확인;
