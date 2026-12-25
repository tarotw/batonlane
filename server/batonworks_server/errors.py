class BatonworksError(Exception):
    status = 400


class Invalid(BatonworksError):
    status = 422


class NotFound(BatonworksError):
    status = 404


class Forbidden(BatonworksError):
    status = 403


class Conflict(BatonworksError):
    """The ticket is not in a state that allows this, or the caller no longer holds its lease."""

    status = 409


class TooMany(BatonworksError):
    status = 429


class Unavailable(BatonworksError):
    """Something Batonworks depends on, such as the directory, did not answer."""

    status = 503
