import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import grpc

import portfolio_pb2                 # generati dal .proto
import portfolio_pb2_grpc
from app.config import CALL_ATTEMPTS, CALL_TIMEOUT, PAUSE, PORTFOLIO_GRPC


class PortfolioUnavailableError(Exception):
    pass


@dataclass
class ApplyReply:
    status: str                      # "APPLIED" o "REJECTED"
    reason: str                      # vuoto se APPLIED
    price: Decimal | None
    price_date: date | None


# Il retry è nel canale
_options = []
if CALL_ATTEMPTS >= 2:
    _options.append(("grpc.service_config", json.dumps({
        "methodConfig": [{
            "name": [{"service": "portfolio.Portfolio"}],
            "retryPolicy": {
                "maxAttempts": min(CALL_ATTEMPTS, 5),
                "initialBackoff": f"{PAUSE}s",
                "maxBackoff": "3s",
                "backoffMultiplier": 2,
                "retryableStatusCodes": ["UNAVAILABLE"],
            },
        }]
    })))

_channel = grpc.insecure_channel(PORTFOLIO_GRPC, options=_options)   # si crea una volta e si riusa
_stub = portfolio_pb2_grpc.PortfolioStub(_channel)


def apply_order(order_id: str, email: str, symbol: str, side: str, quantity: int,
                price: Decimal, price_date: date, request_id: str | None = None) -> ApplyReply:
    """Chiede a portfolio di applicare l'ordine. L'order_id rende la chiamata ripetibile."""
    request = portfolio_pb2.ApplyOrderRequest(
        order_id=order_id, email=email, symbol=symbol, side=side, quantity=quantity,
        price=str(price), price_date=price_date.isoformat(),
    )
    try:
        reply = _stub.ApplyOrder(
            request, timeout=CALL_TIMEOUT, metadata=(("x-request-id", request_id or "-"),),
        )
    except grpc.RpcError as err:
        if err.code() in (grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED):
            raise PortfolioUnavailableError(f"il servizio portfolio non risponde ({err.code().name})") from err
        raise
    return ApplyReply(
        status=reply.status,
        reason=reply.reason,
        price=Decimal(reply.executed_price),
        price_date=date.fromisoformat(reply.price_date),
    )
