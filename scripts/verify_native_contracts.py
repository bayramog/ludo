"""Exercise the installed engine's native contracts, never the source bundle."""

import os
import runpy
import shutil
import struct
import sys
import tempfile
from pathlib import Path


def main():
    import romm_sync_engine
    from romm_sync_engine import sigil_saves, title_ids

    root = Path(__file__).resolve().parents[1]
    package = Path(romm_sync_engine.__file__).resolve().parent
    if package == root / 'engine/romm_sync_engine':
        raise SystemExit('Install the engine wheel; an editable/source import is not evidence')
    if os.environ.get('LUDO_SIGIL_LIB'):
        raise SystemExit('Unset LUDO_SIGIL_LIB to verify the packaged library')
    if not title_ids.sigil_available() or not sigil_saves.available():
        raise SystemExit('Installed Sigil must support identification and collect/restore')
    if not any(shutil.which(cc) for cc in ('cc', 'gcc', 'clang', 'cl')):
        raise SystemExit('A C compiler is required for the native ABI layout check')

    with tempfile.TemporaryDirectory() as directory:
        parent = Path(directory)
        for _ in range(5):
            parent /= 'unicode-\u65e5\u672c-' + 'x' * 48
        if os.name == 'nt':
            parent = Path('\\\\?\\' + str(parent.absolute()))
        parent.mkdir(parents=True)
        image = parent / 'Pok\u00e9mon.iso'
        data = bytearray(0x40)
        data[:6] = b'GALE01'
        struct.pack_into('>I', data, 0x1C, 0xC2339F3D)
        image.write_bytes(data)
        result = title_ids.identify(image, platform='gc')
        assert result is not None and result['title_id'] == '47414C45'
        assert result['from_binary']

        source, target = parent / 'source', parent / 'target'
        source.mkdir()
        target.mkdir()
        name = 'Pok\u00e9mon'
        payload = b'\x11' * 8192
        (source / f'{name}.srm').write_bytes(payload)
        game = sigil_saves.Game(platform='gb')
        unit = sigil_saves.collect(game, 'gambatte', parent / f'{name}.gb', source)
        assert unit.data == payload
        sigil_saves.restore(unit.data, game, 'gambatte', parent / f'{name}.gb', target)
        assert (target / f'{name}.srm').read_bytes() == payload

    # These standalone scripts insert engine/ into sys.path. Preloading the
    # installed package above keeps their imports bound to its package __path__.
    for name in ('test_title_ids.py', 'test_sigil_saves.py', 'test_save_convert.py'):
        try:
            runpy.run_path(str(root / 'engine/tests' / name), run_name='__main__')
        except SystemExit as exc:
            if exc.code not in (None, 0):
                raise
        assert Path(title_ids.__file__).resolve().parent == package
    print(f'Installed native contracts passed: {package}; Python {sys.version}')


if __name__ == '__main__':
    main()
