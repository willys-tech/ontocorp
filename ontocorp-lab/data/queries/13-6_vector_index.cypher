// 13.6 벡터 인덱스 만들기
CREATE VECTOR INDEX rule_vector IF NOT EXISTS
FOR (c:RuleChunk) ON (c.embedding)
OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}};

// 13.6 인덱스 상태 확인
SHOW VECTOR INDEXES
YIELD name, state, populationPercent, labelsOrTypes, properties
RETURN name, state, populationPercent, labelsOrTypes, properties;
