"""13.8 Claude Desktop용 규정 검색 MCP 서버 (v2.5). 도구는 search_rules 하나이며 읽기 전용입니다.

Claude Desktop이 다음 명령으로 실행합니다(practice/claude_desktop_config.json 참고).
    docker compose -f C:\\ontocorp-lab\\compose.yaml exec -T admin python -m app.rag_mcp
16장의 app/mcp_server.py와 같은 search_rules 함수를 그대로 씁니다.
"""
from mcp.server.fastmcp import FastMCP

from app.mcp_server import search_rules  # 13장의 rule_vector 검색 (16장과 같은 함수)

mcp = FastMCP('OntoCorp 규정 검색', log_level='WARNING')
mcp.tool()(search_rules)  # 도구 하나만 등록

if __name__ == '__main__':
    mcp.run(transport='stdio')  # Claude Desktop과 표준 입출력으로 대화
