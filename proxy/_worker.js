// pages.dev 주소로 들어온 요청을 FastAPI Python Worker로 넘긴다(서비스 바인딩 API).
export default {
  fetch(request, env) {
    return env.API.fetch(request);
  },
};
