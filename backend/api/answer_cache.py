"""
Keeps finished data answers in memory, so that many visitors share one calculation (<= 256 LOC).
Only for the public server: its data cannot change while it runs.
"""

import asyncio
from collections import OrderedDict
from typing import Any, Dict, List, Tuple
from weakref import WeakValueDictionary

from starlette.types import ASGIApp, Message, Receive, Scope, Send

Key = Tuple[str, bytes]


class AnswerCache:
    """Stores successful GET answers up to a number of bytes; the answer unused for longest leaves first."""

    def __init__(self, max_bytes: int) -> None:
        """Starts empty; max_bytes limits the memory for questions and answers together."""
        self.max_bytes, self.used_bytes = max_bytes, 0
        self._answers: "OrderedDict[Key, List[Message]]" = OrderedDict()
        self._locks: "WeakValueDictionary[Key, asyncio.Lock]" = WeakValueDictionary()

    @staticmethod
    def _key(name: str, scope: Scope) -> Key:
        """Names a question: the kind of data plus the exact filters."""
        return name, scope["query_string"]

    @staticmethod
    def _size(key: Key, messages: List[Message]) -> int:
        """Counts the bytes of a question and its answer."""
        return len(key[1]) + sum(len(m.get("body", b"")) for m in messages)

    def has(self, name: str, scope: Scope) -> bool:
        """Tells whether the answer is ready."""
        return scope["method"] == "GET" and self._key(name, scope) in self._answers

    def _store(self, key: Key, messages: List[Message]) -> None:
        """Adds an answer and drops the ones unused for longest when memory is full."""
        size = self._size(key, messages)
        if size > self.max_bytes:
            return
        self._answers[key] = messages
        self.used_bytes += size
        while self.used_bytes > self.max_bytes:
            old_key, old = self._answers.popitem(last=False)
            self.used_bytes -= self._size(old_key, old)

    async def answer(self, app: ASGIApp, name: str, scope: Scope, receive: Receive, send: Send) -> None:
        """Sends the stored answer; otherwise one visitor calculates it while the others wait for the result."""
        if scope["method"] != "GET":
            await app(scope, receive, send)
            return
        key = self._key(name, scope)
        if key not in self._answers:
            lock = self._locks.setdefault(key, asyncio.Lock())
            async with lock:
                if key not in self._answers:
                    messages: List[Dict[str, Any]] = []

                    async def collect(message: Message) -> None:
                        """Holds the answer back until it is complete."""
                        messages.append(message)

                    await app(scope, receive, collect)
                    if messages and messages[0].get("status") == 200:
                        self._store(key, messages)
                    for message in messages:
                        await send(message)
                    return
        self._answers.move_to_end(key)
        for message in self._answers[key]:
            await send(message)
