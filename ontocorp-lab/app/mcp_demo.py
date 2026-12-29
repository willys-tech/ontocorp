"""16.3 MCP 클라이언트로 MCP 서버를 직접 불러 봅니다. Claude Code가 서버와 주고받는 일을 사람이 한 단계씩 해 봅니다.

    python -m app.mcp_demo                                  # 도구 목록만 보기
    python -m app.mcp_demo check_approval request_id=Q-101  # 도구 하나 부르기(인자는 이름=값)
    python -m app.mcp_demo --server app.graph_mcp graph_schema
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def parse(argv):
    server = 'app.mcp_server'
    if argv[:1] == ['--server']:
        server, argv = argv[1], argv[2:]
    tool = argv[0] if argv else None
    args = {}
    for a in argv[1:]:
        k, _, v = a.partition('=')
        args[k] = int(v) if v.isdigit() else v
    return server, tool, args


async def main():
    server, tool, args = parse(sys.argv[1:])
    params = StdioServerParameters(command=sys.executable, args=['-m', server], env=dict(os.environ))
    async with stdio_client(params) as (read, write):              # 1. 서버 실행, 표준 입출력 연결
        async with ClientSession(read, write) as session:
            info = await session.initialize()                       # 2. 인사(initialize)
            print(f'[1 연결] 서버: {info.serverInfo.name} (MCP {info.protocolVersion})')
            tools = (await session.list_tools()).tools              # 3. 도구 목록(tools/list)
            print(f'[2 도구 목록] {len(tools)}개')
            for t in tools:
                need = ', '.join(t.inputSchema.get('required', [])) or '없음'
                print(f'  - {t.name}  (필수 인자: {need})  {t.description.splitlines()[0][:60]}')
            if not tool:
                return
            print(f'[3 도구 호출] {tool} {json.dumps(args, ensure_ascii=False)}')
            result = await session.call_tool(tool, args)            # 4. 도구 호출(tools/call)
            text = ''.join(c.text for c in result.content if getattr(c, 'text', None))
            print('[4 결과] 오류' if result.isError else '[4 결과] JSON')
            try:
                text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
            except ValueError:
                pass
            lines = text.splitlines()
            print('\n'.join(lines[:40]) + (f'\n  … ({len(lines) - 40}줄 더 있음)' if len(lines) > 40 else ''))


if __name__ == '__main__':
    asyncio.run(main())
