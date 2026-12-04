"""Privacy vault: real values encrypted with Fernet, kept for a limited time per conversation."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from cryptography.fernet import Fernet
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cleo.infrastructure.models import VaultEntry

# Assumption L1 (docs/dudas_pendientes.md): keep only what is needed, 30 days.
DEFAULT_TTL = timedelta(days=30)

Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class InMemoryVaultRepository:
    ttl: timedelta = DEFAULT_TTL
    clock: Clock = _utc_now
    _entries: dict[str, dict[str, tuple[str, datetime]]] = field(default_factory=dict)

    async def load(self, thread_id: str) -> dict[str, str]:
        now = self.clock()
        return {
            tag: value
            for tag, (value, expires_at) in self._entries.get(thread_id, {}).items()
            if expires_at > now
        }

    async def save(self, thread_id: str, entries: dict[str, str]) -> None:
        expires_at = self.clock() + self.ttl
        stored = self._entries.setdefault(thread_id, {})
        for tag, value in entries.items():
            stored.setdefault(tag, (value, expires_at))


class PostgresVaultRepository:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        key: str,
        ttl: timedelta = DEFAULT_TTL,
        clock: Clock = _utc_now,
    ) -> None:
        self._sessions = sessions
        self._fernet = Fernet(key)
        self._ttl = ttl
        self._clock = clock

    async def load(self, thread_id: str) -> dict[str, str]:
        async with self._sessions() as session:
            rows = await session.scalars(
                select(VaultEntry).where(
                    VaultEntry.thread_id == thread_id, VaultEntry.expires_at > self._clock()
                )
            )
            return {row.tag: self._fernet.decrypt(row.ciphertext).decode() for row in rows}

    async def save(self, thread_id: str, entries: dict[str, str]) -> None:
        now = self._clock()
        async with self._sessions.begin() as session:
            await session.execute(
                delete(VaultEntry).where(
                    VaultEntry.thread_id == thread_id, VaultEntry.expires_at <= now
                )
            )
            if not entries:
                return
            # A tag never changes its value within a conversation: existing ones are kept.
            await session.execute(
                insert(VaultEntry)
                .values(
                    [
                        {
                            "thread_id": thread_id,
                            "tag": tag,
                            "ciphertext": self._fernet.encrypt(value.encode()),
                            "created_at": now,
                            "expires_at": now + self._ttl,
                        }
                        for tag, value in entries.items()
                    ]
                )
                .on_conflict_do_nothing(index_elements=["thread_id", "tag"])
            )
