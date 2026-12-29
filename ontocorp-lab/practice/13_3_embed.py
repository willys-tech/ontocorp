# 13.4 검색 단위를 384차원 벡터로 바꿔 workspace/rag/vectors.json에 저장합니다.
import json
from pathlib import Path

from app.services.embed import encode          # 실습 이미지에 들어 있는 E5 인코더

chunks = json.loads(Path('workspace/rag/chunks.json').read_text(encoding='utf-8'))
texts = [c['section'] + '\n' + c['text'] for c in chunks]   # 조항 이름까지 함께 벡터화

vectors = []
for i in range(0, len(texts), 6):              # 6개씩 묶어서 변환
    vectors.extend(encode(texts[i:i + 6]))     # 저장할 문장은 passage: 로 변환됨

for c, v in zip(chunks, vectors):
    c['embedding'] = v

Path('workspace/rag/vectors.json').write_text(json.dumps(chunks, ensure_ascii=False), encoding='utf-8')
print('벡터 수:', len(vectors), '/ 차원:', len(vectors[0]))
print('첫 벡터 앞 5개 값:', [round(x, 4) for x in vectors[0][:5]])
