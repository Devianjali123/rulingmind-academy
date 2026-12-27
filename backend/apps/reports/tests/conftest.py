import pytest

from .helpers import reset_clients


@pytest.fixture(autouse=True)
def _fresh_accounts():
    """Each test starts with no signed-in accounts (its database is new)."""
    reset_clients()
    yield
    reset_clients()
