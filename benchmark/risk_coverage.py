"""Sweep automatic support thresholds and render the evaluated risk–coverage curves."""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypedDict
from xml.sax.saxutils import escape


class SupportPoint(TypedDict):
    threshold: float | None
    operating_point: bool
    auto_supported: int
    true_supports: int
    false_supports: int
    cases: int
    non_supported_cases: int
    coverage: float
    false_support_rate: float | None
    false_support_wilson_95: tuple[float, float] | None


def wilson_95(successes: int, total: int) -> tuple[float, float] | None:
    if not total:
        return None
    z = 1.959963984540054
    proportion = successes / total
    denominator = 1 + z**2 / total
    centre = (proportion + z**2 / (2 * total)) / denominator
    half_width = z * math.sqrt(
        proportion * (1 - proportion) / total + z**2 / (4 * total**2)
    )
    half_width /= denominator
    return max(0.0, centre - half_width), min(1.0, centre + half_width)


def sweep_support(
    scores: Sequence[float | None],
    supported: Sequence[bool],
    *,
    operating_threshold: float | None = None,
) -> list[SupportPoint]:
    """Sweep inclusive thresholds while keeping ineligible cases in both denominators.

    Use None for a case that must go to review under a fixed rule. The curve is a
    diagnostic. Pass a threshold selected before evaluating these rows to mark
    the deployment policy on the curve. Tied scores always advance together.
    """
    if len(scores) != len(supported):
        raise ValueError("Each case must have a score and a reference label.")

    totals: Counter[float] = Counter()
    incorrect: Counter[float] = Counter()
    for score, is_supported in zip(scores, supported, strict=True):
        if score is None:
            continue
        if not math.isfinite(score):
            raise ValueError("Scores must be finite. Use None for forced review.")
        totals[score] += 1
        if not is_supported:
            incorrect[score] += 1

    thresholds = set(totals)
    if operating_threshold is not None:
        if not math.isfinite(operating_threshold):
            raise ValueError("The operating threshold must be finite.")
        thresholds.add(operating_threshold)

    cases = len(scores)
    negatives = cases - sum(supported)
    auto_supported = false_supports = 0
    points: list[SupportPoint] = []
    for threshold in [None, *sorted(thresholds, reverse=True)]:
        if threshold is not None:
            auto_supported += totals[threshold]
            false_supports += incorrect[threshold]
        points.append(
            {
                "threshold": threshold,
                "operating_point": threshold is not None
                and threshold == operating_threshold,
                "auto_supported": auto_supported,
                "true_supports": auto_supported - false_supports,
                "false_supports": false_supports,
                "cases": cases,
                "non_supported_cases": negatives,
                "coverage": auto_supported / cases if cases else 0.0,
                "false_support_rate": false_supports / negatives if negatives else None,
                "false_support_wilson_95": wilson_95(false_supports, negatives),
            }
        )
    return points


STYLES = (("#147a7b", ""), ("#4469a8", ' stroke-dasharray="7 4"'), ("#9752a4", ""))


def _percent(value: float) -> str:
    return f"{value * 100:.2f}".rstrip("0").rstrip(".") + "%"


def _panel(
    label: str,
    left: int,
    x_max: float,
    y_max: float,
    target: float,
    series: Mapping[str, Sequence[SupportPoint]],
    *,
    detail: bool = False,
) -> str:
    top, width, height = 204, 423, 266
    right, bottom = left + width, top + height
    clip_id = f"plot-{left}"

    def x(value: float) -> float:
        return left + value / x_max * width

    def y(value: float) -> float:
        return bottom - value / y_max * height

    grid = []
    for tick in range(5):
        fraction = tick / 4
        tx, ty = x(fraction * x_max), y(fraction * y_max)
        grid.append(
            f'<path d="M{tx:.2f} {top}V{bottom} M{left} {ty:.2f}H{right}" class="grid"/>'
            f'<text x="{tx:.2f}" y="{bottom + 26}" text-anchor="middle" class="tick">'
            f'{_percent(fraction * x_max)}</text><text x="{left - 12}" y="{ty + 5:.2f}" '
            f'text-anchor="end" class="tick">{_percent(fraction * y_max)}</text>'
        )

    curves = []
    for index, (name, points) in enumerate(series.items()):
        color, dash = STYLES[index % len(STYLES)]
        coordinates = []
        markers = []
        for point in points:
            rate = point["false_support_rate"]
            if rate is None:
                continue
            px, py = x(point["coverage"]), y(rate)
            coordinates.append(f"{px:.2f},{py:.2f}")
            if point["operating_point"]:
                interval = point["false_support_wilson_95"]
                if interval and detail:
                    lo, hi = map(y, interval)
                    markers.append(
                        f'<path d="M{px:.2f} {lo:.2f}V{hi:.2f} M{px - 4:.2f} {lo:.2f}h8 '
                        f'M{px - 4:.2f} {hi:.2f}h8" stroke="{color}" opacity=".6"/>'
                    )
                description = (
                    f"{name}, frozen threshold. {point['auto_supported']}/{point['cases']} auto-supported. "
                    f"{point['false_supports']}/{point['non_supported_cases']} wrong supports."
                )
                markers.append(
                    f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5.5" fill="white" '
                    f'stroke="{color}" stroke-width="3"><title>{escape(description)}</title></circle>'
                )
        curves.append(
            f'<polyline points="{" ".join(coordinates)}" stroke="{color}"{dash} '
            f'class="curve"/><g>{"".join(markers)}</g>'
        )

    reference = y(target)
    target_label = (
        f'<text x="{right - 8}" y="{reference - 8:.2f}" text-anchor="end" class="target-label">'
        f"{_percent(target)} risk reference</text>"
        if detail
        else ""
    )
    return (
        f'<clipPath id="{clip_id}"><rect x="{left - 1}" y="{top - 1}" '
        f'width="{width + 2}" height="{height + 2}"/></clipPath>'
        f'<text x="{left}" y="177" class="panel-title">{escape(label)}</text>'
        f'<rect x="{left}" y="{top}" width="{width}" height="{height}" fill="#fff"/>'
        f'{"".join(grid)}<path d="M{left} {top}V{bottom}H{right}" class="axis"/>'
        f'<g clip-path="url(#{clip_id})"><path d="M{left} {reference:.2f}H{right}" '
        f'class="reference"/>{"".join(curves)}</g>{target_label}'
        f'<text x="{left + width / 2}" y="{bottom + 55}" class="label" text-anchor="middle">'
        "Auto-support coverage</text>"
    )


def write_risk_coverage_svg(
    series: Mapping[str, Sequence[SupportPoint]],
    output: Path,
    *,
    title: str,
    max_wrong_support_rate: float = 0.01,
) -> None:
    """Write full and low-risk views of the same empirical sweeps as standalone SVG."""
    if not 0 < max_wrong_support_rate <= 1:
        raise ValueError("The reference risk must be in (0, 1].")
    if not series or any(not points for points in series.values()):
        raise ValueError("The chart needs at least one nonempty series.")
    denominators = {
        (point["cases"], point["non_supported_cases"])
        for points in series.values()
        for point in points
    }
    if len(denominators) != 1:
        raise ValueError("All chart series must use the same benchmark denominators.")
    cases, negatives = denominators.pop()
    if not negatives or not cases:
        raise ValueError("The chart needs cases with non-supported reference labels.")

    all_points = [point for points in series.values() for point in points]
    risk_max = max(point["false_support_rate"] or 0.0 for point in all_points)
    full_y = math.ceil(max(0.02, risk_max, max_wrong_support_rate) * 10) / 10
    detail_y = min(1.0, max_wrong_support_rate * 2)
    detail_coverage = max(
        point["coverage"]
        for point in all_points
        if (point["false_support_rate"] or 0.0) <= detail_y
    )
    detail_x = min(1.0, max(0.10, math.ceil(detail_coverage * 10) / 10 + 0.10))

    legend = []
    for index, name in enumerate(series):
        color, dash = STYLES[index % len(STYLES)]
        lx = 54 + (index % 3) * 362
        ly = 125 + (index // 3) * 24
        legend.append(
            f'<line x1="{lx}" y1="{ly}" x2="{lx + 31}" y2="{ly}" '
            f'stroke="{color}" stroke-width="3"{dash}/><text x="{lx + 40}" y="{ly + 5}" '
            f'class="legend">{escape(name)}</text>'
        )

    allowed_false = math.floor(
        math.nextafter(max_wrong_support_rate * negatives, math.inf)
    )
    supported = cases - negatives
    theoretical_limit = (supported + allowed_false) / cases
    footer = (
        f"At {_percent(max_wrong_support_rate)}, at most {allowed_false} of {negatives} non-supported "
        f"cases can be auto-supported. Even all {supported} true supports would cap coverage "
        f"at {_percent(theoretical_limit)}."
    )
    full_panel = _panel(
        "All score thresholds", 104, 1, full_y, max_wrong_support_rate, series
    )
    detail_panel = _panel(
        "Near the risk target",
        654,
        detail_x,
        detail_y,
        max_wrong_support_rate,
        series,
        detail=True,
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="628" viewBox="0 0 1140 628" role="img" aria-labelledby="figure-title figure-description">
<title id="figure-title">{escape(title)}</title>
<desc id="figure-description">Automatic support coverage versus wrong supports among all non-supported cases. Circles mark frozen operating thresholds. {escape(footer)}</desc>
<style>
  text {{ font-family: system-ui, sans-serif; fill: #152033; }}
  .title {{ font-size: 28px; font-weight: 700; }}
  .panel-title {{ font-size: 18px; font-weight: 650; }}
  .caption, .tick, .target-label {{ font-size: 13px; fill: #384760; }}
  .label, .legend {{ font-size: 14px; font-weight: 550; }}
  .grid {{ stroke: #dce3ed; fill: none; }}
  .axis {{ stroke: #8b9bb2; fill: none; }}
  .curve {{ fill: none; stroke-width: 2.5; }}
  .reference {{ stroke: #a36721; stroke-width: 1.5; stroke-dasharray: 5 4; }}
  .target-label {{ fill: #75440e; paint-order: stroke fill; stroke: #fff; stroke-width: 5; }}
</style>
<rect width="1140" height="628" rx="14" fill="#f7f9fd"/>
<text x="54" y="52" class="title">{escape(title)}</text>
<text x="54" y="82" class="caption">{cases} eligible claims · y-axis uses all {negatives} non-supported cases · x-axis uses all {cases} claims</text>
{"".join(legend)}
<text transform="translate(30 338) rotate(-90)" class="label" text-anchor="middle">Wrong-support rate</text>
{full_panel}
{detail_panel}
<text x="54" y="565" class="caption">Circles mark thresholds fixed before evaluation. Whiskers in the detail view show pointwise 95% Wilson intervals, clipped to the panel.</text>
<text x="54" y="589" class="caption">{escape(footer)}</text>
<text x="54" y="613" class="caption">The sweeps describe this sample. The risk reference is a tuning target, and the coverage ceiling is theoretical.</text>
</svg>
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
