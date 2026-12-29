// 17.5 내가 적재한 스냅샷과 관리자 화면이 반영한 스냅샷 비교
MATCH (n:OntoEntity)
RETURN left(n.snapshot, 12) AS 스냅샷, count(*) AS 개체수
ORDER BY 스냅샷;

MATCH (m:LabMeta {id: 'graph_active'})
RETURN left(m.snapshot, 12) AS 활성스냅샷;
