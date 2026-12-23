"""Domain and security exception hierarchy."""


class NexgileError(Exception):
    """Base application error."""


class TenantContextError(NexgileError):
    """Raised when a tenant-scoped DB operation runs without firm_id context."""


class PermissionDeniedError(NexgileError):
    """Raised when the current actor lacks permission for the target resource."""


class NotFoundError(NexgileError):
    """Raised when a requested entity does not exist or is out of scope."""


class ValidationError(NexgileError):
    """Raised when domain invariants or input rules are violated."""


class ConflictError(NexgileError):
    """Raised on duplicate or conflicting state transitions."""
