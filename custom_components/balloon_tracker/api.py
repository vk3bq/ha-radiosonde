import asyncio
from urllib.parse import urlsplit
import aiohttp

async def fetch(session, base):
    parsed = urlsplit(base)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Expected an HTTP(S) receiver URL')
    async def get(path):
        async with session.get(base + path, timeout=aiohttp.ClientTimeout(total=10), allow_redirects=False) as response:
            response.raise_for_status()
            if response.status != 200:
                raise ValueError('Unexpected response status')
            # Auto-RX 1.9.0 uses json.dumps without an application/json Content-Type.
            data = await response.json(content_type=None)
            if not isinstance(data, dict):
                raise ValueError('Expected a JSON object')
            return data
    archive, tasks = await asyncio.gather(get('/get_telemetry_archive'), get('/get_task_list'))
    return archive, tasks
