from dashboard_ui import show_chart, show_table
from persian import fa, tip
from report_exports import download_report

import altair as alt
import pandas as pd
import streamlit as st


FIELDS = {"country", "active_member", "churn", "products_number", "age", "tenure",
          "balance", "credit_card", "credit_score"}


def enrich(customers, clean):
    bands = [
        ("age", "Age band", [0, 25, 35, 45, 55, 65, float("inf")],
         ["زیر ۲۵ سال", "25-34", "35-44", "45-54", "55-64", "65+"]),
        ("tenure", "Tenure", [0, 2, 5, 10, float("inf")],
         ["کمتر از ۲ سال", "۲ تا ۴ سال", "۵ تا ۹ سال", "۱۰ سال و بیشتر"]),
    ]
    for field, label, edges, names in bands:
        if field in customers:
            values = pd.to_numeric(customers[field], errors="coerce")
            clean[label] = pd.cut(values, edges, labels=names, right=False).astype("string")
    if "credit_card" in customers:
        clean["Card ownership"] = pd.to_numeric(customers.credit_card, errors="coerce").map(
            {0: "بدون کارت", 1: "دارای کارت"})
    for field, name in [("balance", "Balance"), ("credit_score", "Credit score")]:
        if field in customers:
            values = pd.to_numeric(customers[field], errors="coerce")
            clean[name] = values.replace([float("inf"), float("-inf")], float("nan"))
    if "Balance" in clean:
        balance = clean["Balance"]
        clean["Balance status"] = balance.map(
            lambda v: "صفر" if v == 0 else ("مثبت" if v > 0 else "منفی"),
            na_action="ignore")
    return clean


def segment_fields(frame):
    fields = ["Country", "Activity", "Products", "Age band", "Tenure", "Card ownership", "Balance status"]
    return [field for field in fields if field in frame and frame[field].notna().any()]


def refine_selection(customers, mask):
    with st.sidebar.expander("فیلترهای تکمیلی"):
        for field in segment_fields(customers)[2:]:
            options = sorted(customers[field].dropna().unique())
            selected = st.multiselect(fa(field), options, placeholder="همه مقادیر")
            if selected:
                mask &= customers[field].isin(selected)
        st.caption("فیلتر تکمیلی خالی، همهٔ مقادیر از جمله داده‌های نامشخص را شامل می‌شود.")
    return customers.loc[mask]


def cohort_comparison(customers, selected):
    rest = customers.loc[~customers.index.isin(selected.index)]
    st.subheader("مقایسهٔ گروه انتخابی با سایر مشتریان")
    if rest.empty:
        st.info("برای ساختن دو گروه قابل مقایسه، فیلترهای مشتریان را محدود کنید.")
        return
    gap = (selected.churn.mean() - rest.churn.mean()) * 100
    st.write(f"نرخ ریزش گروه انتخابی **{selected.churn.mean():.2%}** و نرخ ریزش "
             f"سایر مشتریان **{rest.churn.mean():.2%}** است (اختلاف: {gap:+.2f} واحد درصد).")
    records = []
    for label, frame in [("گروه انتخابی", selected), ("سایر مشتریان", rest)]:
        row = {"Group": label, "Customers": len(frame), "Departures": int(frame.churn.sum()),
               "Churn (%)": round(frame.churn.mean() * 100, 2)}
        for field in ["Balance", "Credit score"]:
            if field in frame:
                row[f"Median {field.lower()}"] = frame[field].median()
                row[f"Known {field.lower()}"] = int(frame[field].count())
        records.append(row)
    report = pd.DataFrame(records)
    st.caption("هر مشتری فقط در یکی از دو گروه قرار دارد. میانه از مقادیر ثبت‌شدهٔ همان گروه محاسبه می‌شود. "
               "واحد ماندهٔ حساب همان واحد پول فایل منبع است.")
    show_table(report.rename(columns=fa))
    download_report("دریافت فایل مقایسهٔ مشتریان", report, "cohort-comparison.csv")


def segment_explorer(frame):
    st.subheader("کدام گروه‌های مشتریان به بررسی نیاز دارند؟")
    fields = segment_fields(frame)
    left, right = st.columns(2)
    first = left.selectbox("گروه‌بندی بر اساس", fields, format_func=fa)
    second = right.selectbox("تفکیک بیشتر بر اساس", ["None"] + [f for f in fields if f != first], format_func=fa)
    keys = [first] if second == "None" else [first, second]
    work = frame.copy()
    for field in keys:
        work[field] = work[field].astype("string").fillna("نامشخص")
    report = work.groupby(keys, as_index=False).agg(
        Customers=("churn", "size"), Departures=("churn", "sum"), Rate=("churn", "mean"))
    report["Gap (pp)"] = (report.Rate - frame.churn.mean()) * 100
    losses = int(frame.churn.sum())
    report["Share of departures (%)"] = report.Departures / losses * 100 if losses else float("nan")
    report["Churn (%)"] = report.pop("Rate") * 100
    left, right = st.columns(2)
    sort = left.selectbox("معیار رتبه‌بندی", ["Departures", "Churn (%)", "Customers"], format_func=fa)
    minimum = right.number_input("حداقل تعداد مشتری در هر گروه", min_value=1, value=1, step=1)
    report = report.loc[report.Customers >= minimum].sort_values(
        [sort] + keys, ascending=[False] + [True] * len(keys))
    if report.empty:
        st.info("هیچ گروهی به حداقل تعداد مشتری نمی‌رسد. حداقل را کاهش دهید یا فیلترها را تغییر دهید.")
        return
    top = report.head(10).copy()
    top["Segment"] = top[keys].agg(" / ".join, axis=1)
    chart = alt.Chart(top).mark_bar(color="#367c80", cornerRadiusEnd=4, size=17).encode(
        y=alt.Y("Segment:N", title=None, sort=top.Segment.tolist(), axis=alt.Axis(labelLimit=180)),
        x=alt.X(field=sort, type="quantitative", title=fa(sort)),
        tooltip=[*[tip(k, "nominal") for k in keys], tip("Customers"), tip("Departures"),
                 tip("Churn (%)", format=".2f"),
                 tip("Gap (pp)", format="+.2f")])
    st.caption(f"نمایش {len(top)} گروه از {len(report)} گروه واجد شرایط. "
               f"مبنای اختلاف نرخ، کل گروه انتخابی است ({frame.churn.mean():.2%}).")
    show_chart(chart.properties(height=68 + 32 * len(top)))
    with st.expander("جزئیات گروه‌ها به ترتیب رتبه"):
        show_table(report.round(2).rename(columns=fa))
    download_report("دریافت رتبه‌بندی گروه‌ها", report, "ranked-segments.csv")
