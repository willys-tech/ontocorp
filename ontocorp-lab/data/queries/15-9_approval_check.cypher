// 15.9 승인 요건 점검: 규정 제5조 ②(부서장 + 본부장 또는 위임자)와 ⑤(본인 승인 금지)를 질의로 확인
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (q:OntoEntity {kind: 'TravelRequest', snapshot: m.snapshot})-[:FOR_TRIP]->(t)
MATCH (t)-[:TRAVELER]->(p)-[:BELONGS_TO]->(d)-[:HEADED_BY]->(head)
OPTIONAL MATCH (q)-[:HAS_APPROVAL]->(a)-[:APPROVED_BY]->(ap)
WITH q, t, p, head, collect(CASE WHEN a.status = 'APPROVED' THEN ap.id END) AS 승인자
RETURN q.id AS 신청서, q.status AS 상태, p.name AS 출장자,
       date(t.end_date) > date(t.start_date) AS 숙박,
       CASE WHEN head = p THEN '본인이 부서장'
            WHEN head.id IN 승인자 THEN '있음' ELSE '없음' END AS 부서장승인,
       size([x IN 승인자 WHERE x <> head.id AND x <> p.id]) AS 그밖의승인,
       p.id IN 승인자 AS 본인승인
ORDER BY 신청서;
