// 17.2 관리자 화면으로 다시 적재한 뒤 RuleChunk 수가 그대로인지 확인
MATCH (n:RuleChunk)
RETURN count(n) AS 전체, sum(CASE WHEN n.active THEN 1 ELSE 0 END) AS 활성;
