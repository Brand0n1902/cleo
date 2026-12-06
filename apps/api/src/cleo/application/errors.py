"""The only errors a tool needs to handle when talking to a company."""


class DebtNotFound(Exception):
    """The debt does not exist for this customer (or belongs to someone else)."""

    def __init__(self, debt_id: str) -> None:
        super().__init__(f"Debt {debt_id} not found for this customer")
        self.debt_id = debt_id


class AgreementRejected(Exception):
    """The company refused the agreement because of one of its business rules."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class CompanyUnavailable(Exception):
    """The company API did not answer in time, failed, or sent data Cléo cannot trust."""
