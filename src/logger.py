import logging
import structlog
import sys
import os
from logging.handlers import TimedRotatingFileHandler

def setup_logger():
    # Ensure logs directory exists
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # Standard logging handlers
    console_handler = logging.StreamHandler(sys.stdout)
    file_handler = TimedRotatingFileHandler(
        filename=os.path.join(log_dir, "bridge.log"),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )

    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[console_handler, file_handler]
    )

logger = structlog.get_logger()
