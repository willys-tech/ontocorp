// 13.5 RuleChunk 노드가 저장되었는지 확인
MATCH (n:RuleChunk {active: true})
RETURN count(n) AS 검색단위, count(DISTINCT n.section) AS 조항수,
       min(size(n.embedding)) AS 최소차원, max(size(n.embedding)) AS 최대차원;

// 13.5 제10조의 검색 단위 보기
MATCH (n:RuleChunk)
WHERE n.section CONTAINS '제10조'
RETURN n.section AS 조항, left(n.text, 25) AS 앞부분
ORDER BY n.text;
