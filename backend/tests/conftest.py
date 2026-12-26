import asyncio
import sys

import pytest


@pytest.fixture(scope="session")
def event_loop_policy():
    """
    Use a Psycopg-compatible event loop on Windows.

    Keep the default event loop policy on Linux and macOS.
    """

    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()

    return asyncio.DefaultEventLoopPolicy()