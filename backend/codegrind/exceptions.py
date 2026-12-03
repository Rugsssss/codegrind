import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


logger = logging.getLogger("codegrind")


def api_exception_handler(exc, context):
    """DRF handles its own errors (validation, 403, 404, 503...). Anything
    else is a bug: log it with the traceback for us, and return a generic 500 to the user."""
    response = exception_handler(exc, context)

    if response is None:
        view = context.get("view")
        logger.exception(
            "Unhandled error in %s",
            type(view).__name__ if view else "unknown view",
            exc_info=exc,
        )
        response = Response(
            {"detail": "Something went wrong on our side. Please try again."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response
