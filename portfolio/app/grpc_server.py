import logging
import time
from datetime import date
from decimal import Decimal, InvalidOperation

import grpc

import portfolio_pb2                 # generati dal .proto
import portfolio_pb2_grpc
from app import service
from app.config import REPLY_DELAY
from app.db import SessionLocal

logger = logging.getLogger("portfolio-service")


def _request_id(context) -> str:
    for key, value in context.invocation_metadata():
        if key == "x-request-id":
            return value
    return "-"


class PortfolioService(portfolio_pb2_grpc.PortfolioServicer):
    """Implementazione del servizio gRPC: traduce il messaggio, chiama service.apply_order, risponde."""

    def ApplyOrder(self, request, context):
        request_id = _request_id(context)

        try:
            price = Decimal(request.price)
            price_date = date.fromisoformat(request.price_date)
        except (InvalidOperation, ValueError):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "prezzo o data non validi")

        with SessionLocal() as session:
            try:
                result = service.apply_order(
                    session, request.order_id, request.email, request.symbol,
                    request.side, request.quantity, price, price_date,
                )
            except service.InvalidOrderError as err:
                logger.info("request_id=%s order_id=%s INVALID_ARGUMENT %s",
                            request_id, request.order_id, err)
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(err))

        logger.info("request_id=%s order_id=%s email=%s %s %s x%s -> %s %s",
                    request_id, request.order_id, request.email, request.side,
                    request.symbol, request.quantity, result.status, result.reason)

        # Simulazione di una risposta persa: l'ordine è già stato applicato e salvato,
        # ma la risposta parte in ritardo. Se REPLY_DELAY supera la deadline del client,
        # il client ritenta con lo stesso order_id e riceve lo stesso risultato.
        time.sleep(REPLY_DELAY)

        return portfolio_pb2.ApplyOrderReply(
            status=result.status,
            executed_price=f"{result.price:.4f}",
            price_date=result.price_date.isoformat(),
            reason=result.reason,
        )
