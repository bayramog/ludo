"""Wait for a desktop Engine.call future with a clear timeout error.

The unpackaged Windows backend serves every plugin method on one asyncio
loop and blocks the HTTP thread on fut.result(). A hung coroutine used
to leave the UI on a blank window (get_config never returned). A
timeout cannot unblock a loop that is stuck in synchronous work — that
work has to run off the loop — but it does let the HTTP handler return
a readable error instead of waiting forever.
"""

RPC_CALL_TIMEOUT = 15


def wait_rpc_result(fut, timeout=RPC_CALL_TIMEOUT, method='RPC'):
    """Return fut.result(timeout=...), or raise TimeoutError with context."""
    try:
        return fut.result(timeout=timeout)
    except TimeoutError as exc:
        raise TimeoutError(
            f'{method} did not finish within {timeout}s'
        ) from exc
