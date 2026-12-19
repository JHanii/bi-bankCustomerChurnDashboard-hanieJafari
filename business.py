import math
from decimal import Decimal

import altair as alt
import pandas as pd
import streamlit as st

from analyst import segment_fields
from dashboard_ui import show_chart, show_table
from persian import fa, tip
from report_exports import download_report


def paired_chart(frame, group, measures, title, extra):
    """Compare two shares or rates on the same axis for each group."""
    view = frame.head(15).melt(id_vars=[group, *extra], value_vars=measures,
                               var_name="Measure", value_name="Fraction")
    view["Measure"] = view["Measure"].map(fa)
    measures = [fa(name) for name in measures]
    base = alt.Chart(view).encode(
        y=alt.Y(field=group, type="nominal", sort=frame[group].head(15).tolist(), title=None),
        x=alt.X("Fraction:Q", title=fa(title), axis=alt.Axis(format=".0%"), scale=alt.Scale(zero=True)),
    )
    link = base.mark_line(color="#839298", strokeWidth=2).encode(
        detail=alt.Detail(field=group, type="nominal"), order="Fraction:Q")
    points = base.mark_point(filled=True, size=110).encode(
        color=alt.Color("Measure:N", title=None, scale=alt.Scale(domain=measures, range=["#498989", "#b26347"]),
                        legend=alt.Legend(orient="bottom")),
        shape=alt.Shape("Measure:N", title=None, scale=alt.Scale(domain=measures, range=["circle", "diamond"]),
                        legend=alt.Legend(orient="bottom")),
        tooltip=[tip(group, "nominal"), tip("Measure", "nominal"),
                 tip("Fraction", format=".2%"), *[tip(col) for col in extra]],
    )
    show_chart((link + points).properties(height=90 + 40 * len(frame.head(15))))
    if len(frame) > 15:
        st.caption("نمودار ۱۵ گروه اول را نشان می‌دهد. فایل خروجی شامل همهٔ گروه‌هاست.")


def balance_report(frame):
    st.subheader("ماندهٔ حساب مشتریان خارج‌شده در کدام گروه‌ها متمرکز است؟")
    if "Balance" not in frame or frame.Balance.count() == 0:
        st.info("برای محاسبهٔ تمرکز مانده، ستون ماندهٔ حساب را به داده‌ها اضافه کنید.")
        return
    field = st.selectbox("بررسی تمرکز مانده بر اساس", segment_fields(frame), format_func=fa)
    known = frame.dropna(subset=["Balance"]).copy()
    known[field] = known[field].astype("string").fillna("نامشخص")
    departed = known.churn.eq(1)
    known["Departing balance"] = known.Balance.clip(lower=0).where(departed, 0)
    report = known.groupby(field, as_index=False).agg(
        Departures=("churn", "sum"), **{"Departing balance": ("Departing balance", "sum")})
    departures = int(departed.sum())
    amount = known["Departing balance"].sum()
    st.caption(f"مانده برای {len(known):,} نفر از {len(frame):,} مشتری انتخابی مشخص است. "
               f"ماندهٔ {departures:,} مشتری خارج‌شده مشخص است. مجموع مانده‌های مثبت به واحد پول منبع محاسبه می‌شود. "
               "اندازه‌گیری برداشت واقعی و سود ازدست‌رفته به داده‌های تراکنش و حاشیهٔ سود نیاز دارد.")
    if not amount:
        st.info("در این گروه برای مشتریان خارج‌شده ماندهٔ مثبتی ثبت نشده است.")
        return
    report["Departure share"] = report.Departures / departures
    report["Balance share"] = report["Departing balance"] / amount
    report["Difference (pp)"] = (report["Balance share"] - report["Departure share"]) * 100
    report = report.sort_values(["Balance share", field], ascending=[False, True])
    top = report.iloc[0]
    st.write(f"سهم **{top[field]}** برابر با **{top['Balance share']:.1%}** از ماندهٔ مشتریان خارج‌شده "
             f"({top['Departing balance']:,.0f} از {amount:,.0f}) و **{top['Departure share']:.1%}** "
             "از تعداد خروج‌های دارای ماندهٔ مشخص است.")
    paired_chart(report, field, ["Departure share", "Balance share"], "سهم از تعداد خروج‌ها یا ماندهٔ حساب‌ها",
                 ["Departures", "Departing balance"])
    download_report("دریافت گزارش تمرکز مانده", report, "balance-concentration.csv")


def age_mix_report(frame):
    st.subheader("با ترکیب سنی یکسان، چقدر از اختلاف ریزش کشورها باقی می‌ماند؟")
    if "Age band" not in frame or frame.Country.nunique() < 2:
        st.info("دست‌کم دو کشور انتخاب کنید و ستون سن را در فایل منبع قرار دهید.")
        return
    cells = frame.groupby(["Age band", "Country"]).churn.agg(["size", "mean"])
    counts = cells["size"].unstack().reindex(columns=sorted(frame.Country.unique())).fillna(0)
    shared = counts.loc[counts.gt(0).all(axis=1)]
    if shared.empty:
        st.info("کشورهای انتخابی بازهٔ سنی مشترکی ندارند. برای مقایسه، فیلترها را تغییر دهید.")
        return
    rates = cells["mean"].unstack().loc[shared.index, shared.columns]
    weights = shared.sum(axis=1) / shared.to_numpy().sum()
    report = pd.DataFrame({
        "Observed": (rates * shared).sum() / shared.sum(),
        "Common age mix": rates.mul(weights, axis=0).sum(),
        "Customers": shared.sum().astype(int),
        "Smallest age group": shared.min().astype(int),
    }).reset_index().sort_values("Common age mix", ascending=False)
    report["Change (pp)"] = (report["Common age mix"] - report.Observed) * 100
    span = (report["Common age mix"].max() - report["Common age mix"].min()) * 100
    st.write(f"با ترکیب سنی یکسان، فاصلهٔ بالاترین و پایین‌ترین نرخ ریزش کشورها **{span:.2f} واحد درصد** است. "
             f"فاصلهٔ مشاهده‌شده برای همین مشتریان **{(report.Observed.max()-report.Observed.min())*100:.2f} واحد درصد** است.")
    st.caption(f"محاسبه بر پایهٔ {int(shared.to_numpy().sum()):,} نفر از {len(frame):,} مشتری انتخابی در "
               f"{len(shared)} بازهٔ سنی مشترک بین همهٔ کشورها انجام شده است. نرخ تعدیل‌شده از توزیع سنی مشترک استفاده می‌کند. "
               "تفاوت‌های دیگر مشتریان نیز می‌توانند بر مقایسه اثر بگذارند.")
    paired_chart(report, "Country", ["Observed", "Common age mix"], "Churn rate",
                 ["Customers", "Smallest age group"])
    with st.expander("وزن گروه‌های سنی و تعداد مشاهدات"):
        detail = cells.reset_index()
        detail = detail.loc[detail["Age band"].isin(shared.index)].copy()
        detail["Pooled age weight (%)"] = detail["Age band"].map(weights) * 100
        detail["Churn (%)"] = detail.pop("mean") * 100
        show_table(detail.rename(columns={"size": "Customers"}).rename(columns=fa).round(2))
    download_report("دریافت مقایسهٔ تعدیل‌شده بر اساس سن", report, "age-adjusted-churn.csv")


def campaign_report(frame):
    st.subheader("کمپین برای رسیدن به نقطهٔ سربه‌سر باید چند مشتری بیشتر حفظ کند؟")
    audience = int(frame.churn.eq(0).sum())
    st.caption(f"جامعهٔ کمپین: هر {audience:,} مشتری باقی‌مانده در گروه انتخابی. "
               "همهٔ مبالغ را با یک واحد پول و برای یک دورهٔ یکسان وارد کنید. "
               "اثر کمپین بر حفظ مشتری را در مقایسه با یک گروه کنترل مشابه بسنجید.")
    if audience == 0:
        st.info("در این گروه هیچ مشتری باقی‌مانده‌ای برای تماس وجود ندارد.")
        return
    left, right = st.columns(2)
    cost = left.number_input("هزینهٔ کمپین به‌ازای هر مشتری مورد تماس", min_value=0., value=None)
    value = right.number_input("حاشیهٔ مشارکت به‌ازای هر مشتری حفظ‌شده به‌واسطهٔ کمپین", min_value=0., value=None,
                               help="حاشیهٔ مشارکت مورد انتظار در دورهٔ برنامه‌ریزی، پیش از کسر هزینه‌های کمپین.")
    if cost is None or value is None:
        st.info("برای محاسبهٔ نقطهٔ سربه‌سر، هر دو مبلغ را وارد کنید.")
        return
    if value == 0:
        st.info("برای محاسبهٔ آستانهٔ حفظ مشتری، حاشیهٔ مشارکت مثبت وارد کنید.")
        return
    spend = Decimal(str(cost)) * audience
    needed = math.ceil(spend / Decimal(str(value)))
    st.metric("تعداد مشتری اضافهٔ لازم برای سربه‌سر شدن", f"{needed:,}")
    st.write(f"هزینهٔ تماس با {audience:,} مشتری **{spend:,.2f}** است. "
             f"برای پوشش این هزینه باید **{needed/audience:.2%}** از مخاطبان به‌واسطهٔ کمپین باقی بمانند.")
    if needed > audience:
        st.warning("تعداد لازم از کل مخاطبان بیشتر است. پیش از اجرای آزمایشی، هزینه یا حاشیهٔ مشارکت را بازبینی کنید.")
    else:
        st.caption("این آستانه را برای ارزیابی اجرای آزمایشی به کار ببرید. امکان دستیابی به آن به تعداد مشتریانی هم بستگی دارد که بدون کمپین خارج می‌شدند.")
    scenario = pd.DataFrame([{"Audience": audience, "Cost per contact": cost, "Contribution per save": value,
                              "Campaign spend": spend, "Break-even additional customers": needed}])
    download_report("دریافت فرضیات کمپین و نقطهٔ سربه‌سر", scenario, "retention-break-even.csv")


def business_reports(frame):
    report = st.radio("موضوع گزارش", ["تمرکز ماندهٔ حساب", "ریزش تعدیل‌شده بر اساس سن", "نقطهٔ سربه‌سر کمپین"],
                      horizontal=True)
    if report == "تمرکز ماندهٔ حساب":
        balance_report(frame)
    elif report == "ریزش تعدیل‌شده بر اساس سن":
        age_mix_report(frame)
    else:
        campaign_report(frame)
