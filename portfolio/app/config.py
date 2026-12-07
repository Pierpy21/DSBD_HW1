import os
from decimal import Decimal

DATABASE_URL = os.environ.get("DATABASE_URL")
USERS_URL = os.environ.get("USERS_URL", "http://users:8001")
GRPC_PORT=int(os.environ.get("GRPC_PORT", "50051"))
CALL_TIMEOUT = float(os.environ.get("CALL_TIMEOUT", "2"))
CALL_ATTEMPTS = int(os.environ.get("CALL_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))            # seconds before the second attempt
REPLY_DELAY = float(os.environ.get("REPLY_DELAY", "0"))  

INITIAL_CASH=Decimal("10000.00")