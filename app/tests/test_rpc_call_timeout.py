"""Desktop Engine.call wait helper times out with a method-named error."""
import sys
import time
from concurrent.futures import Future
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'desktop' / 'backend'))

from rpc_timeout import RPC_CALL_TIMEOUT, wait_rpc_result


def test_wait_rpc_result_returns_the_future_value():
    fut = Future()
    fut.set_result({'configured': True})
    assert wait_rpc_result(fut, timeout=1, method='get_config') == {'configured': True}


def test_wait_rpc_result_names_the_method_when_it_times_out():
    fut = Future()
    t0 = time.perf_counter()
    try:
        wait_rpc_result(fut, timeout=0.2, method='get_emulator_status')
    except TimeoutError as exc:
        message = str(exc)
    else:
        raise AssertionError('wait_rpc_result did not time out')
    elapsed = time.perf_counter() - t0
    assert 'get_emulator_status' in message
    assert '0.2s' in message
    assert elapsed < 1.0


def test_default_rpc_timeout_is_fifteen_seconds():
    assert RPC_CALL_TIMEOUT == 15
