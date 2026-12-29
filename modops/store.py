"""신고 저장소. Worker에서는 KV(REPORTS), 로컬에서는 메모리."""

import json

_memory: dict[str, str] = {}


class Memory:
    async def put(self, key, value):
        _memory[key] = json.dumps(value, ensure_ascii=False)

    async def get(self, key):
        return json.loads(_memory[key]) if key in _memory else None

    async def keys(self, prefix):
        return [k for k in _memory if k.startswith(prefix)]


class KV:
    def __init__(self, kv):
        self.kv = kv

    async def put(self, key, value):
        await self.kv.put(key, json.dumps(value, ensure_ascii=False))

    async def get(self, key):
        value = await self.kv.get(key)
        return json.loads(value) if isinstance(value, str) else None

    async def keys(self, prefix):
        result = await self.kv.list()
        if hasattr(result, "to_py"):
            result = result.to_py()
        entries = result["keys"] if isinstance(result, dict) else result.keys
        names = [str(k["name"] if isinstance(k, dict) else k.name) for k in entries]
        return [n for n in names if n.startswith(prefix)]


def get_store(request):
    env = request.scope.get("env")
    return KV(env.REPORTS) if env is not None else Memory()
