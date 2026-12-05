"""Owner-only local files, without real Google credentials."""
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from tool_calendar.private_files import write_private_text


def test_private_file_is_atomic_and_only_readable_by_owner():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "config" / "token.json"
        write_private_text(path, '{"fake": 1}')
        assert path.read_text(encoding="utf-8") == '{"fake": 1}'
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
        write_private_text(path, '{"fake": 2}')
        assert path.read_text(encoding="utf-8") == '{"fake": 2}'
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert not list(path.parent.glob(".*.tmp"))
