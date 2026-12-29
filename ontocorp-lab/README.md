# 온토코프 3부 실습자료 v3.8

『온톨로지 기반 AI 에이전트 구축』 3부(12~17장) 실습자료입니다. 실습 원고 v3.8과 함께 사용합니다.

## 빠른 시작 (Windows PowerShell)

1. 압축을 풀어 이 폴더가 `C:\ontocorp-lab`이 되게 합니다. Docker Desktop을 실행합니다.
2. `cd C:\ontocorp-lab`
3. `if (-not (Test-Path .env)) { Copy-Item .env.example .env }`
4. `notepad .env`로 `LAB_NEO4J_PASSWORD`를 영문·숫자·하이픈 8자 이상의 본인 암호로 바꾸고 저장합니다.
5. `docker compose up -d --build` (처음에는 이미지·패키지·임베딩 모델을 내려받아 몇 분 걸립니다)
6. `docker compose ps`에서 neo4j가 `healthy`, admin이 `Up`이면 준비된 것입니다.
7. Claude Code를 설치하고 이 폴더에서 `claude`를 실행합니다. Claude Code는 `CLAUDE.md`의 실습 규칙과 `.claude/settings.json`의 허용·금지 규칙을 따릅니다.

Claude Code는 유료 구독(Pro, Max, Team, Enterprise) 또는 Anthropic Console API 계정이 필요합니다. Claude Code 없이도 원고의 회색 상자 명령으로 12~15장과 17장을 모두 진행할 수 있습니다. 16장(AI 에이전트)만 Claude Code가 필요합니다.

## 장별 실습 방법

| 장 | 내용 | 진행 방법 |
|---|---|---|
| 5장 | 기본 RAG·다단계 RAG·GraphRAG 비교 (1부 5장 실습) | `practice/rag_trip.py --mode basic --demo` (multi, graph) |
| 12장 | Docker 환경, 도구 확인, Claude Code 설치 | PowerShell 명령 |
| 13장 | 내부규정 RAG 구축 | `practice/13_*.py` 실행, Neo4j Browser에서 인덱스·검색 |
| 14장 | Protégé OWL 설계 → CSV의 RDF 변환 → SHACL·SPARQL | 독자가 Protégé에서 설계도를 만들고 스크립트로 업무 데이터를 변환 |
| 15장 | Neo4j에 적재하고 Cypher로 조회, 조항과 원문 잇기, 승인 요건 점검, Claude Desktop을 업무 그래프에 연결 | `practice/15_1_load_graph.py`, Neo4j Browser, Claude Desktop |
| 16장 | Claude Code + MCP로 AI 에이전트, 업무 전용 에이전트, 자동 실행 보고서 | `claude mcp add --scope project ontocorp -- docker compose exec -T admin python -m app.mcp_server`, `.claude/agents/approval-checker.md`, `claude -p --agent approval-checker` |
| 17장 | 관리자 화면(http://localhost:8080)에서 13~16장 결과 검증 | 화면 버튼, `practice/17_1_same_graph.py` |

각 장 끝에서 `docker compose exec admin python practice/checkpoint.py 13`(14, 15, 16)으로 그 장의 결과가 책과 같은지 확인합니다.

13.8에서는 Claude Desktop을 실습 환경의 Neo4j에 연결합니다. `practice/claude_desktop_config.json`의 내용을 Claude Desktop의 설정 파일에 넣고 Claude Desktop을 완전히 종료한 뒤 다시 시작하면, Claude가 규정 검색 도구(`app/rag_mcp.py`의 `search_rules`)로 rule_vector를 직접 검색해 답합니다. 설정 파일은 Claude Desktop의 설정 → 개발자(Developer) → Edit Config로 엽니다(Microsoft Store 등에서 설치하면 `%APPDATA%\Claude`가 아닌 다른 폴더에 있습니다). 파일에 이미 있는 `"preferences"` 같은 내용은 지우지 말고 `"mcpServers"` 부분만 추가합니다. 실습 폴더가 `C:\ontocorp-lab`이 아니면 설정의 경로를 바꿉니다.

15.10에서는 `practice/claude_desktop_config_15.json`의 `"ontocorp-graph"` 부분을 Claude Desktop 설정에 더해, Claude가 업무 그래프를 직접 조회하게 합니다(`app/graph_mcp.py`, 읽기 전용).

Claude Desktop을 쓸 수 없을 때는 `docker compose exec admin python practice/claude_prompt.py "질문" [출장번호]`로 프롬프트를 만들어 Claude 대화창에 붙여 넣고 출장 업무를 묻습니다. 결과는 `workspace/practice/claude_prompt.txt`에도 저장됩니다.

### 실습 스크립트 위치

| PC | 컨테이너 | 내용 |
|---|---|---|
| `C:\ontocorp-lab\practice\` | `/lab/practice/` | 장별 실습 스크립트 (정답 소스)와 체크포인트 |
| `C:\ontocorp-lab\workspace\` | `/lab/workspace/` | 실습 결과 (rag, ontology, practice) |

직접 실행할 때는 `docker compose exec admin python practice/13_2_chunk.py`처럼 입력합니다. Claude Code가 실행할 때는 터미널이 없으므로 `docker compose exec -T …`를 씁니다(CLAUDE.md에 적혀 있습니다).

### MCP 도구 (app/mcp_server.py, 모두 읽기 전용)

| 도구 | 하는 일 | 읽는 곳 |
|---|---|---|
| `search_rules` | 질문과 가까운 규정 조항 검색 | Neo4j RuleChunk · rule_vector (13장) |
| `trip_context` | 출장 하나의 출장자·부서·신청서·승인·숙박 기준·근거 조항 | Neo4j OntoEntity (15장) |
| `list_requests` | 상태별 신청서 목록과 승인 기록 수 | Neo4j OntoEntity (15장) |
| `check_approval` | 승인 요건(제5조 ②·⑤) 점검. 규칙을 코드로 정해 항상 같은 결과 | `data/queries/15-9_approval_check.cypher` (15.9) |
| `lookup_trip` | 원천 CSV의 출장 한 건 | data/legacy/trips.csv |
| `search_lodging` | TourAPI 숙박시설 정보 (`TOUR_API_KEY` 필요) | 한국관광공사 TourAPI |

### Claude Code 설정 (.claude/settings.json)

- 미리 허용: `docker compose ps`, `docker compose logs …`, `docker compose exec -T admin python practice/…`, `docker compose exec -T admin pyshacl …`, ontocorp MCP 도구
- 금지: `.env` 읽기, `data/` 수정, `docker compose down -v`
- 그 밖의 명령은 실행 전에 승인을 묻습니다. 팀에서 같은 규칙을 쓰려면 이 파일을 함께 공유합니다.

## 구성

- Neo4j 5 Community 컨테이너 하나와 사용자 데이터베이스 `neo4j` 하나를 씁니다. 규정 청크(`RuleChunk`), 질문(`RagQuestion`), 업무 개체(`OntoEntity`), RDF 원형(`RDFNode`/`RDF_REL`, 17장)은 라벨로 구분합니다.
- Neo4j Browser http://localhost:7474 (사용자 `neo4j`, 암호는 `.env`), Bolt bolt://localhost:7687
- 원천 `data/`는 수정하지 않습니다. 결과는 `workspace/`에 남습니다.
- `data/legacy`의 CSV 여섯 개는 인사·조직·출장관리·전자결재 시스템의 기록 형식을 본떠 만든 학습용 가상 자료입니다(직원 12명, 부서 4개, 출장 10건, 신청서 10건, 승인기록 6건). 1·2부의 사례(P-101 홍길동, T-101 제주 출장, Q-101 등)를 그대로 포함합니다. 조직 자료에는 팀만 있고 본부와 위임 기록은 없습니다(15.9 참고).
- 규정 원문은 `data/docs/OntoCorp_출장내부규정.docx`입니다. 원문에 승인일·시행일이 없으므로 실습 데이터는 `미확인`으로 둡니다.
- Protégé Desktop(5.6.x)은 독자가 따로 설치합니다. 14.4~14.6에서 만든 설계도를 저장한 후 14.7의 CSV 변환을 실행합니다. 파일을 수정했다면 다시 저장하고 변환을 재실행합니다.

## 정리와 초기화

- `docker compose down`: 컨테이너만 내립니다. Neo4j 데이터 볼륨은 남습니다.
- `docker compose down -v`: Neo4j 데이터 볼륨까지 지웁니다.
- Claude Code에서 MCP 연결을 지우려면 `claude mcp remove ontocorp`

## 변경 사항

### v3.8
- 1부 5장의 세 가지 RAG 비교 실습 `practice/rag_trip.py`를 넣었습니다. PC에 Python을 따로 설치하지 않고 12장에서 만든 환경에서 `docker compose exec admin python practice/rag_trip.py --mode basic --demo`(multi, graph)로 실행합니다.
- 규정 버전 값을 "학습용 규정 식별자 PL-01 v1"로 바꿨습니다(13.3 chunks.json, 14.7 업무 데이터).
- README·CLAUDE.md·AGENTS.md의 버전 표기를 v3.8로 맞췄습니다(실습 원고 v3.8).

### v3.5
- 15장: 적재 스크립트가 규정 조항 개체(R-10-1)를 원문이 같은 13장 검색 단위(RuleChunk)와 `HAS_TEXT`로 잇습니다. 관리자 화면의 그래프 반영(17.5)도 같습니다. 정답 질의 `data/queries/15-5_clause_text.cypher` 추가.
- 15.10: Claude Desktop용 업무 그래프 MCP 서버 `app/graph_mcp.py`(graph_schema, read_cypher, 읽기 전용)와 설정 예 `practice/claude_desktop_config_15.json` 추가.
- 16장: `trip_context`가 조항 원문(clause_text)도 돌려줍니다. MCP 확인용 클라이언트 `app/mcp_demo.py`를 도구 이름=값으로 부를 수 있게 바꾸고, 승인 점검 에이전트 `.claude/agents/approval-checker.md`를 추가했습니다.
- 체크포인트: 15장에 원문 연결과 그래프 조회 도구, 16장에 trip_context 원문 확인을 더했습니다.

### v3.4
- 14.10 질의 파일 `data/queries/14-10_*.rq` 추가. 이전 이름 `14-8_*.rq`, `14-11_*.rq`도 같은 내용으로 남겨 둡니다.
- `practice/14_2_csv_to_ttl.py`의 제10조 금액 출력을 책과 같은 모양(`서울특별시 100000, 광역시 80000, 그 밖의 지역 70000`)으로 정리했습니다.
- README·CLAUDE.md·AGENTS.md의 버전 표기를 v3.4로 맞췄습니다.

### v3.1
- CSV와 OWL 설계를 먼저 확인하고 독자가 만든 TBox에 CSV 기반 ABox를 연결합니다.
- OWLViz 계층 확인과 SHACL4Protege 및 Snap SPARQL 설치·조회 안내를 보강했습니다.
- 손으로 작성한 Turtle 파일을 체크포인트에서 제거하고, 실제 변환된 Q-101 관계를 검사합니다.

### v3.0
- 14장: 독자가 Protégé에서 OWL 설계도 `workspace/ontology/ontocorp-schema.ttl`을 직접 작성합니다. 완성된 설계도나 데이터 TTL은 미리 제공하지 않습니다.
- `practice/14_classes.txt`는 Protégé 클래스 이름 목록이며, 완성된 TTL이 아닙니다. 14장에서는 Turtle을 손으로 작성하지 않고 CSV 변환 결과를 확인합니다.
- `practice/14_check_schema.py`: 설계도의 클래스 11개, 관계 속성 12개, 데이터 속성 11개와 클래스 계층을 확인합니다.
- CSV 변환 스크립트와 관리자 화면이 독자가 작성한 설계도를 읽고 보존합니다. 업무 데이터와 합본은 CSV 변환을 실행할 때 생성됩니다.
- 14장 체크포인트는 설계도의 전체 트리플 수 대신 필수 구조, 데이터 287트리플, 합본, SHACL, SPARQL을 확인합니다.
- 14장 조회문은 `data/queries/14-11_*.rq`에서도 제공하고 이전 이름을 유지합니다.

### v2.6
- README의 Claude Desktop 설정 파일 안내를 Edit Config 기준으로 고침(Microsoft Store 설치는 설정 파일 위치가 다름), 기존 설정에 `"mcpServers"`만 추가하도록 안내

### v2.5
- `app/rag_mcp.py` 추가: Claude Desktop용 규정 검색 MCP 서버(도구 `search_rules` 하나, 16장의 `app/mcp_server.py`와 같은 함수)
- `practice/claude_desktop_config.json` 추가: Claude Desktop 연결 설정 예
- `practice/claude_prompt.py`의 안내 문구를 "제공된 발췌문에서 확인되지 않음"으로 변경

### v2.4
- `practice/q101.ttl`의 설명 주석을 핵심 단어로 줄임(실습 원고 v2.4의 14.3 코드와 같음)
- `practice/claude_prompt.py`와 안내 문서의 "질문 덩어리"를 "프롬프트"로 고침

### v2.3
- 규정 원문(`data/docs/OntoCorp_출장내부규정.docx`) 제11조 ②의 회사 차량 이용일 일비 표기를 별표 1과 같게 고침(12,500원 → 10,000원). 원문 해시가 바뀝니다.

### v2.2
- `practice/claude_prompt.py` 추가: 질문과 가까운 규정 조항 12개(출장번호를 주면 업무 기록, 승인 요건 점검 결과와 그 근거 조항까지)를 모아 Claude 대화창에 붙여 넣을 글을 만듦
- `practice/q101.ttl`에 줄마다 설명 주석(#) 추가

### v2.1
- 관리자 화면 04 영역의 [관계 누락 오류 재현] 버튼 제거(원고에서 일부러 오류를 내는 실습을 뺌)
- `data/queries/15-8_direction.cypher`를 출장 쪽에서 신청서를 찾는 질의로 바꿈
- 04 영역 설명을 "14장에서 만든 Turtle을 대상으로"로 고침

### v2.0
- 15.1 적재 스크립트(`practice/15_1_load_graph.py`, 이전 14_5_load_graph.py)가 SHACL 검사를 통과한 파일만 적재. 관리자 화면의 [Neo4j 그래프에 반영]도 같은 관문을 거침
- 승인 요건 점검 질의 `data/queries/15-9_approval_check.cypher`와 MCP 도구 `check_approval` 추가
- 장 끝 체크포인트 `practice/checkpoint.py` 추가
- Claude Code 권한 설정 `.claude/settings.json` 추가
- 장 구성 변경에 맞춰 정답 질의 파일 이름 변경(14-9_*.rq → 14-8_*.rq, 15-9_labels → 15-8_labels), 관리자 화면 04 영역 표시를 "14·15장 결과"로 변경

### v1.8
- Claude Code 사용 추가: `CLAUDE.md`(실습 규칙·스크립트 위치·명령 형식), 12장 설치, 13~14장 스크립트 실행을 Claude Code로 진행
- `practice/` 폴더를 컨테이너 `/lab/practice`에 연결(compose.yaml)
- MCP 서버에 `search_rules`, `trip_context`, `list_requests` 도구 추가, 도구 설명을 한국어로 정리 (16장 AI 에이전트용)

### v1.6
- 12~16장을 스크립트·질의 중심으로 바꾸고 관리자 화면은 17장 검증용으로 정리, `practice/` 정답 스크립트 추가
- 레거시 CSV를 가상 데이터로 확장(`trips.csv`에 `region_type`), 제10조 지역별 금액으로 출장지마다 숙박 기준 생성
- 컨테이너에 `PYTHONPATH=/lab` 설정

### v1.5
- pydantic 고정(admin 시작 실패 수정), 온톨로지 IRI가 업무 개체로 들어가던 문제, 별표 이름 중복, 로그 정리, PowerShell 한글 깨짐 수정
