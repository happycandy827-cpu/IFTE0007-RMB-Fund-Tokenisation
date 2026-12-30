"""Integer-only mock RMB ledger; cash cents, share base units, NAV scaled 1e8."""

from dataclasses import dataclass, replace

SHARE_SCALE = 10**6
NAV_SCALE = 10**8
PAYMENT_DENOMINATOR = 10**12  # cents * 1e6 shares / (shares * 1e8 NAV)
MAX_UINT256 = 2**256 - 1


class FinancialError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def positive_int(value: object, *, allow_zero: bool = False) -> int:
    if type(value) is not int or value < 0 or value > MAX_UINT256 or (value == 0 and not allow_zero):
        raise FinancialError("INVALID_INTEGER_UNITS")
    return value


def decimal_units(value: object, *, allow_zero: bool = False) -> int:
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal() or len(value) > 78:
        raise FinancialError("INVALID_DECIMAL_STRING")
    if len(value) > 1 and value[0] == "0":
        raise FinancialError("INVALID_DECIMAL_STRING")
    return positive_int(int(value), allow_zero=allow_zero)


def nav_e8(net_assets_cents: int, share_units: int) -> int:
    positive_int(net_assets_cents)
    positive_int(share_units)
    result = net_assets_cents * PAYMENT_DENOMINATOR // share_units
    if result == 0:
        raise FinancialError("ZERO_NAV")
    return result


def quote_cash_cents(share_units: int, price_e8: int) -> int:
    positive_int(share_units)
    positive_int(price_e8)
    result = share_units * price_e8 // PAYMENT_DENOMINATOR
    if result == 0:
        raise FinancialError("ZERO_CASH_PAYMENT")
    return result  # floor to RMB 0.01; fractional residual remains in fund


@dataclass(frozen=True)
class Ledger:
    cash_cents: int
    overnight_cents: int
    term_cents: int
    interest_receivable_cents: int
    liabilities_cents: int
    share_units: int

    def __post_init__(self) -> None:
        for value in vars(self).values():
            positive_int(value, allow_zero=True)
        if self.liabilities_cents > self.gross_assets_cents:
            raise FinancialError("NEGATIVE_NET_ASSETS")

    @property
    def gross_assets_cents(self) -> int:
        return self.cash_cents + self.overnight_cents + self.term_cents + self.interest_receivable_cents

    @property
    def net_assets_cents(self) -> int:
        return self.gross_assets_cents - self.liabilities_cents

    def nav_e8(self) -> int:
        return nav_e8(self.net_assets_cents, self.share_units)


def redeem(ledger: Ledger, shares: int, *, actual_cash_cents: int) -> tuple[Ledger, int]:
    positive_int(shares)
    positive_int(actual_cash_cents, allow_zero=True)
    if shares > ledger.share_units:
        raise FinancialError("SHARES_EXCEED_SUPPLY")
    payout = quote_cash_cents(shares, ledger.nav_e8())
    if payout > ledger.cash_cents or payout > actual_cash_cents:
        raise FinancialError("INSUFFICIENT_LIQUIDITY")
    return replace(ledger, cash_cents=ledger.cash_cents - payout, share_units=ledger.share_units - shares), payout


def mature_term(ledger: Ledger, *, principal_cents: int, interest_cents: int) -> Ledger:
    positive_int(principal_cents)
    positive_int(interest_cents, allow_zero=True)
    if principal_cents != ledger.term_cents or interest_cents != ledger.interest_receivable_cents:
        raise FinancialError("MATURITY_CLAIM_MISMATCH")
    return replace(ledger, cash_cents=ledger.cash_cents + principal_cents + interest_cents,
                   term_cents=0, interest_receivable_cents=0)
