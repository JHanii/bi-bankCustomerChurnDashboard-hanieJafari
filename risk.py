"""Segment-level monitoring of observed customer churn."""

from statistics import NormalDist

import altair as alt
import pandas as pd
import streamlit as st

from analyst import segment_fields
from dashboard_ui import show_chart, show_table
from persian import fa, tip
from report_exports import download_report


ABOVE = "بالاتر از مرجع"
OVERLAP = "شامل نرخ مرجع"
BELOW = "پایین‌تر از مرجع"
STATUSES = [ABOVE, OVERLAP, BELOW]
COLORS = ["#ae5036", "#748396", "#24776f"]


def risk_summary(frame, fields, benchmark):
    groups = frame[fields].astype("string").fillna("نامشخص")
    report = groups.assign(churn=frame.churn).groupby(fields, as_index=False).churn.agg(
        Customers="size", Departures="sum")
    n = report.Customers
    rate = report.Departures / n
    z = NormalDist().inv_cdf(0.975)
    denominator = 1 + z**2 / n
    center = (rate + z**2 / (2 * n)) / denominator
    margin = z * ((rate * (1 - rate) + z**2 / (4 * n)) / n)**0.5 / denominator
    low = (center - margin).clip(lower=0).mask(report.Departures.eq(0), 0)
    high = (center + margin).clip(upper=1).mask(report.Departures.eq(n), 1)
    report["Retained"] = n - report.Departures
    report["Churn (%)"] = rate * 100
    report["Lower bound (%)"] = low * 100
    report["Upper bound (%)"] = high * 100
    report["Portfolio churn (%)"] = benchmark * 100
    report["Risk status"] = OVERLAP
    report.loc[low > benchmark, "Risk status"] = ABOVE
    report.loc[high < benchmark, "Risk status"] = BELOW
    return report.sort_values(["Churn (%)", "Customers"], ascending=False, kind="stable")


def risk_monitor(frame, benchmark):
    by_pair = "کشور و وضعیت فعالیت"
    dimension = st.selectbox("ریسک ریزش را در کدام گروه‌ها بررسی کنیم؟",
                             [by_pair, *segment_fields(frame)], format_func=fa)
    fields = ["Country", "Activity"] if dimension == by_pair else [dimension]
    report = risk_summary(frame, fields, benchmark)
    above = report.loc[report["Risk status"].eq(ABOVE)]
    st.subheader(f"{len(above):,} گروه با ریزش بالاتر از نرخ مرجع")
    st.caption(f"نرخ مرجع کل مشتریان: {benchmark:.2%}. هر نقطه نرخ مشاهده‌شده و هر خط بازهٔ "
               "۹۵٪ ویلسون آن گروه است. اگر کل بازه بالاتر یا پایین‌تر از مرجع باشد، گروه "
               "در همان دسته قرار می‌گیرد. بازه‌های پهن‌تر بیانگر عدم قطعیت بیشترند.")
    plot = report.head(15).copy()
    plot["Segment"] = plot[fields].agg(" / ".join, axis=1)
    color = alt.Color(field="Risk status", type="nominal", legend=None,
                      scale=alt.Scale(domain=STATUSES, range=COLORS))
    base = alt.Chart(plot).encode(
        y=alt.Y("Segment:N", title=None, sort=plot.Segment.tolist(), axis=alt.Axis(labelLimit=180)),
        color=color,
        tooltip=[*[tip(field, "nominal") for field in fields], tip("Customers"), tip("Departures"),
                 tip("Churn (%)", format=".2f"), tip("Lower bound (%)", format=".2f"),
                 tip("Upper bound (%)", format=".2f"), tip("Risk status", "nominal")],
    )
    axis = alt.Axis(labelExpr="datum.value + '%'", tickCount=6)
    points = base.mark_point(filled=True, size=85).encode(
        x=alt.X(field="Churn (%)", type="quantitative", title="نرخ ریزش", axis=axis))
    intervals = base.mark_rule(strokeWidth=3).encode(
        x=alt.X(field="Lower bound (%)", type="quantitative", title="نرخ ریزش", axis=axis),
        x2=alt.X2(field="Upper bound (%)"))
    reference = alt.Chart(pd.DataFrame({"value": [benchmark * 100]})).mark_rule(
        color="#81909c", strokeDash=[4, 4]).encode(x="value:Q")
    show_chart((reference + intervals + points).properties(height=70 + 34 * len(plot)))
    if len(report) > len(plot):
        st.caption("نمودار ۱۵ گروه اول بر اساس نرخ ریزش را نشان می‌دهد. گزارش کامل شامل همهٔ گروه‌هاست.")

    counts = report.groupby("Risk status").Retained.sum().reindex(STATUSES, fill_value=0)
    remaining = int(counts.sum())
    if remaining:
        st.subheader(f"{counts[ABOVE] / remaining:.1%} از مشتریان باقی‌مانده در گروه‌های بالاتر از مرجع هستند")
        donut = counts.rename("Retained").reset_index()
        donut["Share (%)"] = 100 * donut.Retained / remaining
        chart_col, summary_col = st.columns([1, 2])
        with chart_col:
            arcs = alt.Chart(donut.loc[donut.Retained.gt(0)]).mark_arc(innerRadius=52, outerRadius=80).encode(
                theta=alt.Theta("Retained:Q", stack=True), color=color,
                tooltip=[tip("Risk status", "nominal"), tip("Retained"), tip("Share (%)", format=".1f")])
            show_chart(arcs.properties(height=175))
        with summary_col:
            for status, count in counts.items():
                st.write(f"**{status}** · {int(count):,} مشتری ({count / remaining:.1%})")
            if counts[ABOVE]:
                priority = above.loc[above.Retained.idxmax()]
                name = " / ".join(str(priority[f]) for f in fields)
                st.write(f"برای بررسی علت ریزش، **{name}** با **{int(priority.Retained):,} مشتری باقی‌مانده** "
                         "از بزرگ‌ترین گروه‌های بالاتر از مرجع است.")
    else:
        st.info("در انتخاب فعلی مشتری باقی‌مانده‌ای برای بررسی ترکیب ریسک وجود ندارد.")
    st.caption("این گزارش وضعیت گروه‌ها را در همین مقطع توصیف می‌کند. نرخ مرجع شامل خود گروه‌هاست. "
               "پیش‌بینی خروج فردی یا ارزیابی روند زمانی به داده و اعتبارسنجی جداگانه نیاز دارد.")
    with st.expander("جزئیات پایش ریسک گروه‌ها"):
        show_table(report.round(2).rename(columns=fa))
    download_report("دریافت گزارش پایش ریسک", report, "churn-risk-monitor.csv")
