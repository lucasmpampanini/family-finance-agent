from __future__ import annotations

import logging
from pathlib import Path

from family_finance_agent.shared.audit import AUDIT_LOGGER_NAME


def configure_logging(level: str = "INFO", audit_log_file: str = "logs/audit.log") -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    audit_path = Path(audit_log_file)
    audit_path.parent.mkdir(parents=True, exist_ok=True)

    audit_logger = logging.getLogger(AUDIT_LOGGER_NAME)
    audit_logger.setLevel(logging.INFO)
    audit_logger.propagate = False

    for handler in list(audit_logger.handlers):
        audit_logger.removeHandler(handler)

    file_handler = logging.FileHandler(audit_path, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    audit_logger.addHandler(file_handler)
