"""Single event loop pool. Selection and reservation happen without an await."""

from dataclasses import dataclass
from hashlib import blake2s
from typing import Literal

Policy = Literal["round-robin", "weighted", "least-connections", "ip-hash"]


@dataclass
class Server:
    name: str
    url: str
    weight: int
    healthy: bool = False
    enabled: bool = True
    active: int = 0
    completed: int = 0
    failures: int = 0
    credit: int = 0

    @property
    def ready(self):
        return self.enabled and self.healthy


class Pool:
    def __init__(self, servers):
        self.servers = servers
        self.cursor = 0
        self.policy: Policy = "round-robin"

    def configure(self, policy: Policy):
        self.policy = policy
        self.cursor = 0
        for server in self.servers:
            server.credit = 0

    def reserve(self, ip: str, exclude: str | None = None):
        ordered = self.servers[self.cursor:] + self.servers[:self.cursor]
        candidates = [s for s in ordered if s.ready and s.name != exclude]
        if not candidates:
            return None
        if self.policy == "weighted":
            for s in candidates:
                s.credit += s.weight
            chosen = max(candidates, key=lambda s: s.credit)
            chosen.credit -= sum(s.weight for s in candidates)
        elif self.policy == "ip-hash":
            # Rendezvous hashing preserves assignments among surviving nodes.
            chosen = max(candidates, key=lambda s: blake2s(f"{ip}|{s.name}".encode()).digest())
        else:
            chosen = (min(candidates, key=lambda s: s.active)
                      if self.policy == "least-connections" else candidates[0])
            self.cursor = (self.servers.index(chosen) + 1) % len(self.servers)
        chosen.active += 1
        return chosen
