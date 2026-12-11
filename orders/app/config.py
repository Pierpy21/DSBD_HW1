import os

DATABASE_URL = os.environ["DATABASE_URL"]   # obbligatoria
USERS_URL = os.environ.get("USERS_URL", "http://users:8001")
MARKET_DATA_URL = os.environ.get("MARKET_DATA_URL", "http://market-data:8002")
PORTFOLIO_GRPC = os.environ.get("PORTFOLIO_GRPC", "portfolio:50051")

CALL_TIMEOUT = float(os.environ.get("CALL_TIMEOUT", "2"))
CALL_ATTEMPTS = int(os.environ.get("CALL_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))

# per simulare una risposta persa
REPLY_DELAY = float(os.environ.get("REPLY_DELAY", "0"))
