"""What a download is doing, as the user reads it, from the progress updates
RomMClient.download_rom gives its callback."""
from .i18n_msg import Msg

EXTRACTING = Msg('engine.download.extracting', 'Extracting…')


def step(info, plain=''):
    """(message, detail) for a progress update; ``plain`` for a download with
    nothing more to say about it."""
    if info.get('message'):
        return info['message'], info.get('detail') or ''
    if info.get('extracting') is not None:
        return EXTRACTING, ''
    if info.get('completed'):
        return Msg('engine.download.finishing', 'Finishing…'), ''
    attempt, attempts = info.get('attempt'), info.get('attempts')
    if not attempt:
        return plain, ''
    if info.get('reconnecting'):
        return (Msg('engine.download.retrying', f'Retrying ({attempt}/{attempts})…',
                    attempt=attempt, attempts=attempts),
                Msg('engine.download.lostResume', 'connection lost, resuming')
                if info['reconnecting'] == 'resume' else
                Msg('engine.download.lostRestart', 'connection lost, starting over'))
    return Msg('engine.download.attempt', f'Attempt {attempt}/{attempts}',
               attempt=attempt, attempts=attempts), ''
