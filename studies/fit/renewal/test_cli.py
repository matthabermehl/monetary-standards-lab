"""Run the normal CLI through real exclusive archive creation."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import __main__ as cli


class ReplayCommand(TestCase):
    def test_private_archive_is_created_once(self):
        def write_record(archive, **inputs):
            archive.write('{"world": 103001}\n')
            return {"jobs": inputs["jobs"]}

        with TemporaryDirectory() as directory:
            path = Path(directory) / "worlds.jsonl"
            args = ["renewal", *["data"]*8, str(path), "--jobs", "2"]
            report = StringIO()
            with patch("sys.argv", args), patch.object(cli, "run", side_effect=write_record), \
                    redirect_stdout(report):
                cli.main()
                with self.assertRaises(FileExistsError):
                    cli.main()
            self.assertEqual(json.loads(report.getvalue()), {"jobs": 2})
            self.assertEqual(json.loads(path.read_text()), {"world": 103001})
            self.assertFalse(path.stat().st_mode & 0o077)
