"""16장 실습 에이전트를 PowerShell에서 실행합니다. 생성형 모델은 사용하지 않습니다."""
import asyncio,json
from app.services.agent import run_agent
if __name__=='__main__':
    print(json.dumps(asyncio.run(run_agent()),ensure_ascii=False,indent=2))
