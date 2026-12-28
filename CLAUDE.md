# Anthropic API 사용 규칙

- Anthropic API를 호출할 때는 항상 `claude-haiku-5-5` 모델을 사용한다. 코드, 스크립트, 테스트, 예제에 모두 적용한다.
- 사용자가 명시적으로 요청하지 않는 한 다른 모델로 바꾸지 않는다.
- API 키는 환경변수 `MY_ANTHROPHIC_API_KEY`에서 읽는다(이 철자 그대로). SDK가 자동으로 읽지 않으므로 클라이언트에 직접 넘긴다.
- 키 값은 출력하거나 커밋하지 않는다.
- API 호출이 실패하면 Claude Code 헤드리스 모드(`claude -p --model claude-haiku-5-5`)로 같은 요청을 보내고, 그 응답을 API 응답처럼 처리한다. 스크립트에도 이 대체 경로를 넣는다.
- 헤드리스 모드를 쓸 때는 `--tools ""`로 도구를 끄고, 어느 경로를 썼는지 stderr에 표시한다.
- 웹 배포는 wrangler 대신 Cloudflare API를 직접 호출하는 `python deploy.py <디렉터리> <프로젝트 이름>`으로 한다. 토큰은 환경변수 `CLOUDFLARE_API_TOKEN`에서 읽는다.
