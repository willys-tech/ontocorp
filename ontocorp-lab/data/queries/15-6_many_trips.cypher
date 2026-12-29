// 15.6 출장지별 출장 수와 기본상한
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (t:OntoEntity {kind: 'DomesticTrip', snapshot: m.snapshot})-[:DESTINATION]->(loc)<-[:APPLIES_TO]-(rate)
RETURN loc.name AS 출장지, count(t) AS 출장수, rate.amount AS 기본상한
ORDER BY 출장수 DESC, 출장지;

// 15.6 부서별 출장
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (d:OntoEntity {kind: 'Department', snapshot: m.snapshot})<-[:BELONGS_TO]-(e)<-[:TRAVELER]-(t)
WITH d, t ORDER BY t.id
RETURN d.name AS 부서, count(t) AS 출장수, collect(t.id) AS 출장
ORDER BY 부서;

// 15.6 승인 기록이 아직 없는 신청서
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (q:OntoEntity {kind: 'TravelRequest', snapshot: m.snapshot})-[:REQUESTED_BY]->(p)
WHERE NOT (q)-[:HAS_APPROVAL]->()
RETURN q.id AS 신청서, q.status AS 상태, p.name AS 신청자
ORDER BY 신청서;
