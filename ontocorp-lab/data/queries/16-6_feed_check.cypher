// 16.6 TourAPI 조회가 성공해 저장된 마지막 기록 (성공 이력이 없으면 결과 없음)
MATCH (f:ExternalFeed {id: 'tourapi-jeju'})
OPTIONAL MATCH (run:ExternalRun {id: f.latest_success})-[:HAS_OBSERVATION]->(item:ExternalObservation)
RETURN f.latest_success AS 실행ID, f.fetched_at AS 조회시각, count(item) AS 저장시설수;
