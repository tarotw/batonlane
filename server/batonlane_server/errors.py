class BatonlaneError(Exception):
    status = 400


class Invalid(BatonlaneError):
    status = 422


class NotFound(BatonlaneError):
    status = 404


class Forbidden(BatonlaneError):
    status = 403


class Conflict(BatonlaneError):
    """The ticket is not in a state that allows this, or the caller no longer holds its lease."""

    status = 409


class TooMany(BatonlaneError):
    status = 429


class Unavailable(BatonlaneError):
    """Something Batonlane depends on, such as the directory, did not answer."""

    status = 503
