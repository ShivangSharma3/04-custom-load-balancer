from collections import Counter

import pytest

from load_balancer.pool import Pool, Server


@pytest.fixture
def pool():
    return Pool([Server(k, k, w, healthy=True) for k, w in zip("ABC", (3, 2, 1))])


def test_rotation(pool):
    assert [pool.reserve("x").name for _ in range(6)] == list("ABCABC")


def test_weights(pool):
    pool.configure("weighted")
    assert Counter(pool.reserve("x").name for _ in range(60)) == {"A": 30, "B": 20, "C": 10}


def test_least_busy(pool):
    pool.configure("least-connections")
    pool.servers[0].active = 5
    assert [pool.reserve("x").name for _ in range(4)] == list("BCBC")


def test_sticky_failover(pool):
    pool.configure("ip-hash")
    first = pool.reserve("client")
    assert pool.reserve("client") is first
    first.healthy = False
    assert pool.reserve("client") is not first


def test_exclusion(pool):
    pool.servers[0].enabled = False
    pool.servers[1].healthy = False
    assert pool.reserve("x", "C") is None
