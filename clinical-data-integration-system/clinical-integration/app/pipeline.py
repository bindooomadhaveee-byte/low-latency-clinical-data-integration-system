"""Async ingestion pipeline: endpoints enqueue (microseconds), a worker batches writes."""
import asyncio
import time
from typing import List
from .models import Observation
from .store import Store


class Pipeline:
    def __init__(self, store: Store, batch_size: int = 100, flush_ms: int = 20, maxsize: int = 10000):
        self.store = store
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
        self.batch_size = batch_size
        self.flush_s = flush_ms / 1000
        self._task = None
        self.processed = 0
        self.last_batch_latency_ms = 0.0

    async def start(self):
        self._task = asyncio.create_task(self._worker())

    async def stop(self):
        await self.queue.join()
        if self._task:
            self._task.cancel()

    async def submit(self, obs: List[Observation]):
        if self.queue.maxsize - self.queue.qsize() < len(obs):
            raise asyncio.QueueFull
        for o in obs:
            self.queue.put_nowait(o)  # QueueFull -> API returns 503 (backpressure)

    async def _worker(self):
        while True:
            batch = [await self.queue.get()]
            deadline = time.monotonic() + self.flush_s
            while len(batch) < self.batch_size:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                try:
                    batch.append(await asyncio.wait_for(self.queue.get(), timeout=remaining))
                except asyncio.TimeoutError:
                    break
            t0 = time.perf_counter()
            try:
                await asyncio.to_thread(self.store.insert_many, batch)
                self.processed += len(batch)
            except Exception as e:  # TODO: dead-letter queue
                print("write failed:", e)
            self.last_batch_latency_ms = (time.perf_counter() - t0) * 1000
            for _ in batch:
                self.queue.task_done()
