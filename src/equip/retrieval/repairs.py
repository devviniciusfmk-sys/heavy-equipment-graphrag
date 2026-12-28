"""Count verified fixes. Pending and rejected reports do not count."""

from collections.abc import Iterable, Mapping

VERIFIED_REPAIRS_SQL = """
SELECT cause_id, count(*)::int
FROM field_reports
WHERE model = %s
  AND status = 'verified'
  AND fixed = true
GROUP BY cause_id
"""


def verified_repairs(
    reports: Iterable[Mapping[str, object]],
    model: str,
) -> dict[str, int]:
    """Group verified fixes by cause node, for one model."""
    counts: dict[str, int] = {}
    for report in reports:
        if report.get("model") != model:
            continue
        if report.get("status") != "verified" or report.get("fixed") is not True:
            continue
        cause = report.get("cause_id")
        if not isinstance(cause, str):
            continue
        counts[cause] = counts.get(cause, 0) + 1
    return counts
