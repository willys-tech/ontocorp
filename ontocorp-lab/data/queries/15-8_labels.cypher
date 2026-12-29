// 15.8 데이터베이스 전체를 라벨별로 세기
MATCH (n)
RETURN labels(n)[0] AS 라벨, count(*) AS 개수
ORDER BY 라벨;
