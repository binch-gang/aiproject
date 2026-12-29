// 로컬 실행: node mystery/local.mjs  (접속 코드 local, http://127.0.0.1:8767)
// Worker를 그대로 돌린다. API 호출이 실패하면 claude -p(헤드리스)로 같은 요청을 보내고 API 응답 모양으로 바꾼다.
import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import worker, { callApi } from './web/_worker.js';

function headless(body) {
  const answered = body.messages.length > 1;
  const system = `${body.system}\n\n# 도구\n${body.tools.map(t => `- ${t.name}: ${t.description} 입력 ${JSON.stringify(t.input_schema.properties)}`).join('\n')}\n도구를 부를 때는 calls에 적는다. reply에는 말할 내용만 적는다.${answered ? ' 도구 결과가 이미 왔으므로 calls는 비우고 reply를 완성한다.' : ''}`;
  const prompt = body.messages.map(m => typeof m.content === 'string' ? m.content
    : m.content.map(b => b.type === 'text' ? `[네 말] ${b.text}` : b.type === 'tool_use' ? `[네가 부른 도구] ${b.name} ${JSON.stringify(b.input)}` : `[도구 결과] ${b.content}`).join('\n')).join('\n\n');
  const schema = { type: 'object', additionalProperties: false, required: ['reply', 'calls'], properties: { reply: { type: 'string' },
    calls: { type: 'array', items: { type: 'object', required: ['name', 'input'], properties: { name: { type: 'string', enum: body.tools.map(t => t.name) }, input: { type: 'object' } } } } } };
  const args = ['-p', '--model', body.model, '--effort', 'low', '--safe-mode', '--tools', '', '--no-session-persistence', '--system-prompt', system, '--output-format', 'json', '--json-schema', JSON.stringify(schema)];
  return new Promise((resolve, reject) => {
    const child = spawn('claude', args, { cwd: tmpdir(), timeout: 180000 });
    let out = '';
    child.stdout.on('data', d => { out += d; });
    child.on('error', reject);
    child.on('close', () => {
      try {
        const { reply, calls } = JSON.parse(out).structured_output;
        const use = answered ? [] : calls;
        console.error('[claude -p]', use.map(c => c.name).join(',') || '-');
        resolve({ stop_reason: use.length ? 'tool_use' : 'end_turn', content: [...(reply ? [{ type: 'text', text: reply }] : []), ...use.map((c, i) => ({ type: 'tool_use', id: `toolu_local_${i}`, name: c.name, input: c.input }))] });
      } catch { reject(new Error('claude -p 응답을 읽지 못했습니다')); }
    });
    child.stdin.end(prompt);
  });
}

const env = { ACCESS_CODE: 'local', STATE_KEY: 'local-state-key', MY_ANTHROPHIC_API_KEY: process.env.MY_ANTHROPHIC_API_KEY,
  async LLM(body) {
    try { const res = await callApi(env, body); console.error('[api]'); return res; }
    catch (e) { console.error(`API 호출 실패(${e.message}), claude -p로 대체합니다`); return headless(body); }
  } };

createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/') return res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(await readFile(new URL('./web/index.html', import.meta.url)));
  if (!req.url.startsWith('/api/')) return res.writeHead(404).end();
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const out = await worker.fetch(new Request('http://local' + req.url, { method: req.method, headers: req.headers, body: req.method === 'POST' ? Buffer.concat(chunks) : undefined }), env);
  res.writeHead(out.status, { 'content-type': 'application/json' }).end(await out.text());
}).listen(8767, '127.0.0.1', () => console.log('http://127.0.0.1:8767 (접속 코드: local)'));
