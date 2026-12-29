# OntoCorp 3부 실습 안내 (Claude Code용, v3.8)

이 폴더는 『온톨로지 기반 AI 에이전트 구축』 3부(12~17장) 실습 환경입니다. 독자는 온톨로지·RAG를 처음 배우는 사람입니다. 아래 규칙을 지켜 실습을 도와주세요.

## 대답하는 방식
- 한국어로, 쉬운 말로 설명합니다. 전문 용어는 처음 나올 때 한 줄로 풀어 줍니다.
- 명령을 실행하기 전에 무엇을 왜 실행하는지 한 문장으로 말합니다.
- 실행 결과에서 독자가 확인해야 할 숫자(예: 검색 단위 100개, 업무 데이터 287트리플)를 짚어 줍니다.
- 결과가 책과 다르면 원인을 추측하지 말고 로그와 파일을 확인해 근거를 보여 줍니다.
- "체크포인트"를 요청받으면 `practice/checkpoint.py <장번호>`를 실행하고, 결과의 [다름] 항목만 골라 원인과 다시 할 절을 알려 줍니다.

## 실습 환경
- 컨테이너 두 개: `admin`(Python 3.12, 실습 스크립트, MCP 서버), `neo4j`(Neo4j 5.26 Community).
- 시작: `docker compose up -d --build` / 상태: `docker compose ps`
- Python 스크립트는 반드시 admin 컨테이너 안에서 실행합니다. PC의 Python으로 실행하지 않습니다.
  - 형식: `docker compose exec -T admin python practice/<파일>.py`
  - Claude Code의 명령 실행은 터미널(TTY)이 없으므로 `exec` 뒤에 항상 `-T`를 붙입니다. `docker exec <컨테이너이름>`을 직접 쓰지 말고 `docker compose exec -T`를 씁니다.
  - `.claude/settings.json`이 위 형식의 실습 스크립트 실행과 ontocorp MCP 도구를 미리 허용해 둡니다. 다른 명령은 독자에게 승인을 받습니다.
  - 컨테이너 안의 작업 폴더는 `/lab`이며 PC의 이 폴더와 다음처럼 연결되어 있습니다.

| PC (C:\ontocorp-lab) | 컨테이너 (/lab) | 내용 |
|---|---|---|
| practice\ | /lab/practice | 장별 실습 스크립트와 체크포인트 |
| workspace\ | /lab/workspace | 실습 결과 (rag, ontology, practice) |
| data\ | /lab/data (이미지에 포함) | 규정 원문, 레거시 CSV, 정답 질의 (수정 금지) |
| app\ | /lab/app (이미지에 포함) | 관리자 화면, MCP 서버, 실습 에이전트 |

## 장별 스크립트
| 절 | 스크립트 | 만드는 것 |
|---|---|---|
| 5장 | practice/rag_trip.py --mode basic·multi·graph --demo | 1부 5장의 세 가지 RAG 검색 비교 (규정 원문 발췌, 생성 모델 없음) |
| 13.2 | practice/13_1_look.py | 규정 DOCX 구조 출력 |
| 13.3 | practice/13_2_chunk.py | workspace/rag/chunks.json (검색 단위 100개) |
| 13.4 | practice/13_3_embed.py | workspace/rag/vectors.json (384차원 벡터 100개) |
| 13.5 | practice/13_4_load.py | Neo4j RuleChunk 노드 100개 |
| 13.7 | practice/13_5_ask.py "질문" | Neo4j RagQuestion 노드 (질문 벡터) |
| 14.6 | practice/14_check_schema.py | 독자가 Protégé에서 저장한 OWL 설계도의 필수 항목 확인 |
| 14.7 | practice/14_2_csv_to_ttl.py | 설계도를 읽고 CSV를 RDF로 변환하여 업무 데이터와 합본 생성 |
| 14.9 | practice/14_3_shacl_demo.py | 메모리 사본에서 관계 누락을 재현하고 SHACL 결과 확인 |
| 14.10 | practice/14_4_sparql.py <rq파일> | SPARQL 결과 출력 |
| 15.1 | practice/15_1_load_graph.py [ttl파일] | SHACL 검사 통과 시 Neo4j OntoEntity 58개, 관계 90개, 규정 원문 연결(HAS_TEXT) 1개 |
| 15.10 | app/graph_mcp.py (Claude Desktop이 실행, 설정 예: practice/claude_desktop_config_15.json) | Claude Desktop용 업무 그래프 MCP 서버 (graph_schema, read_cypher, 읽기 전용) |
| 16.3 | python -m app.mcp_demo [도구 이름=값 …] | MCP 서버를 직접 불러 도구 목록과 결과 확인 |
| 16.4 | claude mcp add --scope project ontocorp -- docker compose exec -T admin python -m app.mcp_server | .mcp.json (프로젝트 MCP 설정) |
| 16.6 | .claude/agents/approval-checker.md | 승인 점검 업무 전용 에이전트(서브에이전트) |
| 16.7 | claude -p --agent approval-checker "…" | 승인 점검 보고서 (workspace/practice/approval_report.md) |
| 17.3 | practice/17_1_same_graph.py | 독자 TTL과 기준 구현 TTL 비교 |
| 13.8 | app/rag_mcp.py (Claude Desktop이 실행, 설정 예: practice/claude_desktop_config.json) | Claude Desktop용 규정 검색 MCP 서버 (search_rules) |
| 15.10 | practice/claude_prompt.py "질문" [출장번호] | Claude 대화창에 붙여 넣을 프롬프트 (workspace/practice/claude_prompt.txt) |
| 각 장 끝 | practice/checkpoint.py 13, 14, 15, 16 | 그 장의 결과를 책의 기대값과 비교 |

- SHACL 검사: `docker compose exec -T admin pyshacl -s workspace/ontology/shapes.ttl workspace/ontology/ontocorp-protege.ttl`
- 15.1의 적재 스크립트는 SHACL 검사를 먼저 하고, 통과하지 못한 파일은 적재하지 않습니다(종료 코드 1). 오류가 아니라 의도한 관문입니다.
- Cypher 실행(암호를 화면에 드러내지 않는 방법):
  `docker compose exec -T neo4j sh -c 'cypher-shell -u neo4j -p "$LAB_NEO4J_PASSWORD" --format plain "MATCH (n) RETURN count(n);"'`
- 정답 질의 파일: data/queries/ (13-*.cypher, 14-10_*.rq, 15-*.cypher(15-5_clause_text는 조항 → 원문). 14-8_*·14-11_*.rq는 같은 내용의 이전 이름). 승인 요건 점검 질의는 15-9_approval_check.cypher이며, MCP 도구 check_approval이 같은 질의를 씁니다.

## 지켜야 할 것
- `data/`의 원문과 CSV는 수정하지 않습니다. 실험용 파일은 `workspace/`에 만듭니다.
- 14장 OWL 설계도 `workspace/ontology/ontocorp-schema.ttl`은 독자가 Protégé에서 직접 만듭니다. 이 설계도를 대신 생성하거나 덮어쓰지 않습니다. 설계도를 수정했다면 14.7의 CSV 변환을 다시 실행합니다.
- 설계도의 전체 트리플 수는 Protégé에서 추가한 선언이나 이름표에 따라 달라질 수 있습니다. 필수 클래스·속성, 관계와 데이터 검사 결과로 확인합니다.
- `.env`의 암호와 TourAPI 키를 화면에 출력하거나 다른 곳에 복사하지 않습니다.
- `docker compose down -v`, 볼륨 삭제, 파일 삭제처럼 되돌리기 어려운 일은 실행 전에 독자에게 확인받습니다.
- 관리자 화면(http://localhost:8080)의 버튼은 17장 검증용입니다. 12~16장에서는 스크립트로 진행합니다.
- 15.5의 원문 연결(HAS_TEXT)은 조항 개체와 원문이 글자까지 같은 13장 검색 단위를 잇습니다. 0이면 13장의 검색 단위가 있는지 먼저 확인합니다.
- 승인 요건 판단은 check_approval의 결과를 근거로 설명합니다. 그래프에 없는 승인 기록을 있다고 하거나, 기록이 없다는 것만으로 "승인되지 않았다"고 단정하지 않습니다.
