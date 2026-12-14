import pytest

from support.data import REFUNDS


@pytest.fixture(autouse=True)
def empty_ledger():
    REFUNDS.clear()
    yield
    REFUNDS.clear()
