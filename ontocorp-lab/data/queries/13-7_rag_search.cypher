// 13.7 가장 최근에 저장한 질문으로 규정 검색
MATCH (q:RagQuestion)
WITH q ORDER BY q.asked_at DESC LIMIT 1
CALL db.index.vector.queryNodes('rule_vector', 5, q.embedding)
YIELD node, score
WHERE node.active = true
RETURN node.section AS 조항, left(node.text, 30) AS 앞부분, round(score, 3) AS 점수
ORDER BY 점수 DESC;
