// 15.5 출장지 → 숙박 기준 → 조항 → 규정
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (t:OntoEntity {id: 'T-101', snapshot: m.snapshot})-[:DESTINATION]->(loc:OntoEntity)
MATCH (rate:OntoEntity)-[:APPLIES_TO]->(loc)
MATCH (rate)-[:BASED_ON]->(clause:OntoEntity)-[:PART_OF]->(policy:OntoEntity)
RETURN t.id AS 출장, loc.name AS 출장지, rate.amount AS 기본상한,
       clause.id AS 조항, policy.effective_date_status AS 시행일확인;
