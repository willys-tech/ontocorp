// 15.5 조항 → 원문: 업무 그래프의 조항(R-10-1)에서 13장의 규정 검색 단위로
MATCH (m:LabMeta {id: 'graph_active'})
MATCH (t:OntoEntity {id: 'T-101', snapshot: m.snapshot})-[:DESTINATION]->(loc:OntoEntity)
MATCH (rate:OntoEntity)-[:APPLIES_TO]->(loc)
MATCH (rate)-[:BASED_ON]->(clause:OntoEntity)-[:HAS_TEXT]->(txt:RuleChunk)
RETURN t.id AS 출장, rate.amount AS 기본상한, clause.id AS 조항,
       txt.section AS 원문위치, txt.text AS 원문;

// 15.5 그림으로 보기: 출장에서 원문까지 한 경로
MATCH (m:LabMeta {id: 'graph_active'})
MATCH p = (t:OntoEntity {id: 'T-101', snapshot: m.snapshot})-[:DESTINATION]->(loc)
          <-[:APPLIES_TO]-(rate)-[:BASED_ON]->(clause)-[:HAS_TEXT]->(txt:RuleChunk)
RETURN p;
