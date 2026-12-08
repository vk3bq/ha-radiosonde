"""HTTP transport for an explicitly configured aircraft receiver."""
import json
import time
import aiohttp
from .adsb import endpoint_candidates, validate_document

MAX_BYTES = 4 * 1024 * 1024


async def fetch_aircraft(session, url):
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=5),
                           allow_redirects=False, headers={"Cache-Control": "no-cache"}) as response:
        if response.status != 200:
            raise ValueError("Receiver HTTP error")
        buffer = bytearray()
        async for chunk in response.content.iter_chunked(65536):
            buffer.extend(chunk)
            if len(buffer) > MAX_BYTES:
                raise ValueError("Receiver response too large")
        data = json.loads(buffer)
        validate_document(data, time.time())
        return data


async def discover_endpoint(session, url):
    for candidate in endpoint_candidates(url):
        try:
            await fetch_aircraft(session, candidate)
        except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError):
            continue
        return candidate
    raise ValueError("No compatible live aircraft.json endpoint")
