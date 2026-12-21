"""Results and price moves pushed over one open connection (Server-Sent Events), on asyncio. Reconnects by itself."""

import asyncio

from harness_racing import AsyncClient, Event


async def main() -> None:
    async with AsyncClient() as hr:
        async def on_event(e: Event) -> None:
            d = e.data or {}
            if e.type == "result":
                print(f"RESULT {d['race']} at {d['result_at']}: {d['url']}")
            elif e.type == "odds":
                print(f"PRICE  {d['race']} #{d['number']} now {d['win']}")
            elif e.type == "abandoned":
                print(f"ABANDONED {d['race']}")

        await hr.stream.listen(on_event, events=["result", "odds", "abandoned"], country=["SE", "FR"])


asyncio.run(main())
