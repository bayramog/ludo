"""A core that can't be downloaded is said in the user's words and language.

"checksum mismatch — download corrupted" was shown as it was; the log has it now.

Run with:  pytest app/tests
"""
from types import SimpleNamespace

import pytest

from ludo_app.backend import LudoBackend


@pytest.mark.parametrize('why, key', [
    ('damaged', 'engine.core.damaged'), ('offline', 'emuUpdates.offline'),
    ('space', 'emuUpdates.noSpace')])
async def test_the_reason_is_translated(why, key):
    b = LudoBackend.__new__(LudoBackend)
    b._retroarch = SimpleNamespace(download_core=lambda core: {
        'success': False, 'core': core, 'message': 'checksum mismatch', 'why': why})
    b._emulator_updates = SimpleNamespace(
        exclusive=lambda: SimpleNamespace(release=lambda: None))
    result = await b.download_core('dolphin')
    assert result['message_key'] == key
    assert 'checksum' not in result['message']


async def test_an_unexplained_failure_keeps_its_message():
    b = LudoBackend.__new__(LudoBackend)
    b._retroarch = SimpleNamespace(download_core=lambda core: {
        'success': False, 'core': core, 'message': 'No writable folder'})
    b._emulator_updates = SimpleNamespace(
        exclusive=lambda: SimpleNamespace(release=lambda: None))
    assert (await b.download_core('dolphin'))['message'] == 'No writable folder'
