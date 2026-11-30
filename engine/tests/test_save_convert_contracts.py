"""Save conversion selection and explicit unavailable-native-library behavior."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from test_save_convert import C, decisions, names, failures


if __name__ == '__main__':
    decisions()
    names()
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / 'Game.zip'
        target = Path(temporary) / 'Game.srm'
        source.write_bytes(b'original download')
        with patch.object(C.sigil_saves, 'available', return_value=False):
            result = C.convert_into_core(source, target, 'n64', 'mupen64plus_next',
                                         None)
        assert result is False
        assert source.read_bytes() == b'original download'
        assert not target.exists()
    if failures:
        raise SystemExit(1)
    print('ok conversion contracts and unavailable-library recovery')
