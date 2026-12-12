class DomainError(Exception):
    """Base for business errors, with no notion of HTTP.

    Each subclass owns its default `message`, so raising sites carry no text
    and the catalogue of what the API can say lives in this file.
    """

    message = 'Domain error'

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)


class TooManyRequests(DomainError):
    message = 'Too many requests, try again later'

    def __init__(self, retry_after: int, message: str | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class UserAlreadyExists(DomainError):
    message = 'Username or email already exists'


class UserNotFound(DomainError):
    message = 'User not found'


class NotEnoughPermissions(DomainError):
    message = 'Not enough permissions'


class CannotDeleteLastSysadmin(DomainError):
    message = 'Cannot delete the last sysadmin'


class InvalidCredentials(DomainError):
    message = 'Invalid credentials'


class IncorrectLogin(InvalidCredentials):
    message = 'Incorrect email or password'


class InvalidToken(InvalidCredentials):
    message = 'Could not validate credentials'


class IncorrectPassword(DomainError):
    message = 'Current password is missing or incorrect'


class CannotDemoteLastSysadmin(DomainError):
    message = 'Cannot demote the last sysadmin'
