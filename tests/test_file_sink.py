import json
import logging
from pathlib import Path

import pytest

from persistent_logging import configure_file_logger


def test_reconfigure_preserves_utf8_without_duplicate_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "logs" / "app.jsonl"
    logger = logging.getLogger("pcpulse")

    try:
        configure_file_logger(str(path), "INFO")
        logger.info(json.dumps({"event": "до"}, ensure_ascii=False))
        configure_file_logger(str(path), "INFO")
        logger.debug("must not be written")
        logger.info(json.dumps({"event": "после"}, ensure_ascii=False))

        expected = [{"event": "до"}, {"event": "после"}]
        assert [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ] == expected
        assert [
            json.loads(line) for line in capsys.readouterr().out.splitlines()
        ] == expected
    finally:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()
