"""Redis-backed job-id queue shared by API and worker processes."""
from typing import Optional


ATOMIC_ENQUEUE_SCRIPT = """
local added = redis.call('SADD', KEYS[1], ARGV[1])
if added == 0 then
    return 0
end
local pushed = redis.pcall('RPUSH', KEYS[2], ARGV[1])
if type(pushed) == 'table' and pushed.err then
    redis.call('SREM', KEYS[1], ARGV[1])
    return pushed
end
return 1
"""

ATOMIC_DEQUEUE_SCRIPT = """
local job_id = redis.call('LPOP', KEYS[1])
if not job_id then
    return false
end
redis.call('SREM', KEYS[2], job_id)
return job_id
"""

ATOMIC_DISCARD_SCRIPT = """
local removed = redis.call('LREM', KEYS[1], 0, ARGV[1])
redis.call('SREM', KEYS[2], ARGV[1])
return removed
"""


class RedisJobQueue:
    def __init__(self, redis_url: str, queue_name: str = "truven:jobs", client=None):
        self._queue_name = queue_name
        self._queued_set_name = "{0}:queued".format(queue_name)
        self._client = client
        if self._client is None:
            import redis

            self._client = redis.Redis.from_url(redis_url, decode_responses=True)

    @property
    def size(self) -> int:
        return int(self._client.llen(self._queue_name))

    def is_ready(self) -> bool:
        return bool(self._client.ping())

    def enqueue(self, job_id: str) -> None:
        self._client.eval(ATOMIC_ENQUEUE_SCRIPT, 2, self._queued_set_name, self._queue_name, job_id)

    def dequeue(self) -> Optional[str]:
        return self._client.eval(ATOMIC_DEQUEUE_SCRIPT, 2, self._queue_name, self._queued_set_name)

    def discard(self, job_id: str) -> bool:
        removed = self._client.eval(ATOMIC_DISCARD_SCRIPT, 2, self._queue_name, self._queued_set_name, job_id)
        return bool(removed)
