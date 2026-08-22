"""Reading company data.

Input is a plain nested dict — whatever your extraction step produced, from an
LLM or a form or a spreadsheet. :class:`CompanyData` wraps it so methods can
ask for ``"financials.revenue.arr"`` without every method re-implementing
lookup, unit handling and the question of what counts as a real value.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

__all__ = ["CompanyData", "as_number", "is_present"]

_VALUE_KEYS = ("value", "amount")
"""Keys unwrapped when a field arrives as an object rather than a bare number."""


def as_number(raw: Any) -> float | None:
    """Coerce a field to a number, or return ``None`` if it holds no usable one.

    Accepts bare numbers, numeric strings (``"1,200,000"``, ``"€1.2m"`` is not
    parsed — only separators and whitespace are stripped), and the object form
    ``{"value": 1200000, "currency": "EUR"}`` that extraction tools tend to
    produce. Booleans are rejected: ``True`` is not a quantity.
    """
    if raw is None or isinstance(raw, bool):
        return None

    if isinstance(raw, (int, float)):
        return float(raw)

    if isinstance(raw, Mapping):
        for key in _VALUE_KEYS:
            if key in raw:
                return as_number(raw[key])
        return None

    if isinstance(raw, str):
        cleaned = raw.strip().replace(",", "").replace("_", "").replace(" ", "")
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None

    return None


def is_present(raw: Any) -> bool:
    """Whether a field carries information.

    Empty strings, empty collections and ``None`` do not. Zero does not either:
    across these methods every quantity that matters — revenue, team size,
    market size — is meaningless at zero, and treating it as present lets a
    method run on a company that has told you nothing.
    """
    if raw is None:
        return False
    if isinstance(raw, bool):
        return True
    if isinstance(raw, (int, float)):
        return raw > 0
    if isinstance(raw, str):
        return bool(raw.strip())
    if isinstance(raw, Mapping):
        for key in _VALUE_KEYS:
            if key in raw:
                return is_present(raw[key])
        return bool(raw)
    if isinstance(raw, Iterable):
        return bool(list(raw))
    return True


class CompanyData:
    """Dotted-path access over a nested dict of company facts.

    ::

        data = CompanyData({"financials": {"revenue": {"arr": 500_000}}})
        data.number("financials.revenue.arr")   # 500000.0
        data.has("financials.revenue.arr")      # True
        data.number("financials.revenue.mrr")   # None

    Reads are recorded, so a method can report exactly which fields drove its
    result without threading bookkeeping through its arithmetic.
    """

    def __init__(self, raw: Mapping[str, Any] | None = None) -> None:
        if raw is not None and not isinstance(raw, Mapping):
            raise TypeError(f"company data must be a mapping, got {type(raw).__name__}")
        self._raw: Mapping[str, Any] = raw or {}
        self._read: list[str] = []

    @property
    def raw(self) -> Mapping[str, Any]:
        return self._raw

    @property
    def reads(self) -> tuple[str, ...]:
        """Field paths asked for so far, in order, without duplicates."""
        seen: dict[str, None] = {}
        for path in self._read:
            seen.setdefault(path, None)
        return tuple(seen)

    def get(self, path: str, default: Any = None) -> Any:
        """Raw value at ``path``, or ``default``."""
        self._read.append(path)
        node: Any = self._raw
        for part in path.split("."):
            if isinstance(node, Mapping) and part in node:
                node = node[part]
            else:
                return default
        return node if node is not None else default

    def has(self, path: str) -> bool:
        """Whether ``path`` carries a usable value, by :func:`is_present`."""
        return is_present(self.get(path))

    def number(self, path: str, default: float | None = None) -> float | None:
        """Numeric value at ``path``, or ``default`` when absent or unparseable."""
        value = as_number(self.get(path))
        return default if value is None else value

    def require(self, method: str, *paths: str) -> None:
        """Raise :class:`~openvaluation.types.MissingInput` naming every absent path.

        Reports all of them at once: discovering missing inputs one exception
        at a time is a bad way to fill in a form.
        """
        from .types import MissingInput

        missing = [path for path in paths if not self.has(path)]
        if missing:
            raise MissingInput(method, missing)

    def rate(self, path: str, default: float | None = None) -> float | None:
        """A rate at ``path``, normalised to a fraction.

        Growth and margins get written both ways. A value above 1 is read as a
        percentage (``40`` becomes ``0.40``); at or below 1 it is already a
        fraction. The ambiguity at exactly 1.0 resolves to 100%, not 1%, since
        a stated ``1`` far more often means "1" than "one percent" — write
        ``0.01`` when you mean one percent.
        """
        value = self.number(path)
        if value is None:
            return default
        return value / 100.0 if abs(value) > 1 else value

    def count(self, path: str) -> int:
        """Length of a list at ``path``, or a number treated as the count itself."""
        value = self.get(path)
        if isinstance(value, Mapping):
            value = value.get("items", value)
        if isinstance(value, str):
            return 0
        if isinstance(value, Iterable) and not isinstance(value, Mapping):
            return len(list(value))
        number = as_number(value)
        return int(number) if number and number > 0 else 0

    def text(self, path: str, default: str = "") -> str:
        """Lower-cased string at ``path``, for matching against enum values."""
        value = self.get(path)
        if isinstance(value, Mapping):
            for key in ("type", "value", "name"):
                if key in value:
                    value = value[key]
                    break
        return str(value).strip().lower() if value is not None else default

    def __contains__(self, path: str) -> bool:
        return self.has(path)

    def __repr__(self) -> str:
        return f"CompanyData({len(self._raw)} top-level keys)"


def coerce(data: CompanyData | Mapping[str, Any] | None) -> CompanyData:
    """Accept either a :class:`CompanyData` or a plain dict."""
    if isinstance(data, CompanyData):
        return data
    return CompanyData(data)
