"""What every test starts from."""

import pytest

from agent_observability.pizza import state
from agent_observability.pizza.faq.activity import lookups


@pytest.fixture(autouse=True)
def empty_shop():
    """The server keeps carts, orders and FAQ lookups in memory, so one test would see the
    records of the last one."""
    state.sessions.clear()
    state.orders.clear()
    lookups.clear()
