// 15.4 신청서 → 출장, 신청자와 출장자
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (q:OntoEntity {id: 'Q-101', snapshot: m.snapshot})-[:FOR_TRIP]->(t:OntoEntity)
MATCH (q)-[:REQUESTED_BY]->(requester:OntoEntity)
MATCH (t)-[:TRAVELER]->(traveler:OntoEntity)
RETURN q.id AS 신청서, t.id AS 출장, requester.id AS 신청자, traveler.id AS 출장자;

// 15.4 직원 → 부서
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (p:OntoEntity {id: 'P-101', snapshot: m.snapshot})-[:BELONGS_TO]->(d:OntoEntity)
RETURN p.id AS 직원, p.name AS 이름, d.id AS 부서번호, d.name AS 부서명;

// 15.4 신청서 → 승인기록 → 승인자
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (q:OntoEntity {id: 'Q-101', snapshot: m.snapshot})-[:HAS_APPROVAL]->(a)-[:APPROVED_BY]->(p)
RETURN a.id AS 승인기록, a.status AS 결정, p.id AS 승인자, p.name AS 이름;
