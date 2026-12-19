from io import BytesIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from dashboard_ui import show_chart, show_table
from persian import fa, tip
from report_exports import download_report
from business import business_reports
from risk import risk_monitor
from analyst import FIELDS, cohort_comparison, enrich, refine_selection, segment_explorer


DATA = Path(__file__).with_name("Bank Customer Churn Prediction.csv")
ACTIVITY = {0: "غیرفعال", 1: "فعال"}
NEUTRAL = "#64748b"
ACCENT = "#2563a6"
HIGH = "#a63d26"
LOW = "#167368"


@st.cache_data(show_spinner=False, scope="session", max_entries=2)
def load_customers(modified_at, uploaded=None):
    customers = pd.read_csv(DATA if uploaded is None else BytesIO(uploaded), usecols=lambda col: col in FIELDS)
    if not {"country", "active_member", "churn"}.issubset(customers.columns):
        raise ValueError("ستون‌های الزامی در فایل موجود نیستند")
    products = pd.to_numeric(customers.get("products_number", pd.Series(index=customers.index, dtype=float)), errors="coerce")
    products = products.where(products.ge(0) & products.mod(1).eq(0))
    country = customers["country"].astype("string").str.strip().replace({"Germany": "آلمان", "France": "فرانسه", "Spain": "اسپانیا"})
    activity = pd.to_numeric(customers["active_member"], errors="coerce").map(ACTIVITY)
    churn = pd.to_numeric(customers["churn"], errors="coerce")
    valid = country.fillna("").ne("") & activity.notna() & churn.isin([0, 1])
    clean = pd.DataFrame({"Country": country, "Activity": activity, "Products": products, "churn": churn})
    return enrich(customers, clean).loc[valid], int((~valid).sum())


def summarize(customers, groups):
    return (
        customers.groupby(groups, as_index=False)
        .agg(Customers=("churn", "size"), Churned=("churn", "sum"), Rate=("churn", "mean"))
        .sort_values("Rate", ascending=False, kind="stable")
    )


def comparison(rate, benchmark):
    gap = round((rate - benchmark) * 100, 2)
    if gap == 0:
        return "برابر با نرخ مرجع", NEUTRAL
    direction = "بالاتر از" if gap > 0 else "پایین‌تر از"
    return f"{abs(gap):.2f} واحد درصد {direction} نرخ مرجع", HIGH if gap > 0 else LOW


def rate_title(summary, group):
    rate = summary["Rate"].max()
    leaders = summary.loc[summary["Rate"].eq(rate), group].tolist()
    if len(summary) == 1:
        return f"نرخ ریزش {leaders[0]} برابر {rate:.2%} است"
    if len(leaders) > 1:
        return f"بالاترین نرخ مشترک بین {len(leaders)} گروه ({rate:.2%})"
    return f"بیشترین ریزش: {leaders[0]} ({rate:.2%})"


def rate_chart(summary, group, benchmark, domain_max):
    plotted = summary.assign(
        Reference=summary["Rate"].map(lambda rate: comparison(rate, benchmark)[0]),
        Tone=summary["Rate"].map(lambda rate: comparison(rate, benchmark)[1]),
    )
    bars = alt.Chart(plotted).mark_bar(cornerRadiusEnd=3, size=17).encode(
        y=alt.Y(f"{group}:N", title=None, sort=plotted[group].tolist(),
                axis=alt.Axis(labelLimit=150)),
        x=alt.X("Rate:Q", title="نرخ ریزش", axis=alt.Axis(format="%", tickCount=5),
                scale=alt.Scale(domain=[0, domain_max], nice=False)),
        color=alt.Color("Tone:N", scale=None, legend=None),
        tooltip=[tip(group, "nominal"), tip("Customers", format=","),
                 tip("Churned", format=","),
                 alt.Tooltip("Rate:Q", title="نرخ ریزش", format=".2%"),
                 alt.Tooltip("Reference:N", title="مقایسه با کل مشتریان")],
    )
    reference = alt.Chart(pd.DataFrame({"Baseline": [benchmark]})).mark_rule(
        color=NEUTRAL, strokeDash=[5, 4], strokeWidth=2
    ).encode(x="Baseline:Q", tooltip=[tip("Baseline", format=".2%")])
    labels = bars.mark_text(align="right", dx=-5, color="white", fontWeight="bold").encode(
        color=alt.value("white"), text=alt.Text("Rate:Q", format=".2%")
    ).transform_filter(alt.datum.Rate >= domain_max * 0.30)
    return (bars + labels + reference).properties(height=75 + 36 * len(plotted))


st.set_page_config(page_title="تحلیل ریزش مشتریان بانک", layout="wide")
st.html("""
<style>
[data-testid="stMainBlockContainer"], [data-testid="stSidebarContent"],
[data-baseweb="popover"], [role="listbox"], #vg-tooltip-element {
    direction:rtl; text-align:right;
}
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"],
[data-testid="stHeadingWithActionElements"], [data-testid="stMetric"],
[data-testid="stAlertContent"], [data-testid="stCaptionContainer"],
[data-baseweb="tab-list"], [data-baseweb="select"], [role="radiogroup"],
[data-testid="stExpander"] summary, [data-testid="stFileUploaderDropzone"] {
    direction:rtl; text-align:start;
}
[data-testid="stMarkdownContainer"] :is(p,h1,h2,h3,li), .ret-header, .ret-card {
    text-align:right; line-height:1.75;
}
[data-baseweb="menu"] li, [role="option"] {direction:rtl;text-align:right;}
[data-testid="stTabs"] [role="tablist"] {
    display:flex; flex-wrap:wrap; justify-content:flex-start; gap:.4rem;
    padding:.45rem; border:1px solid color-mix(in srgb,currentColor 18%,transparent);
    border-radius:14px; background:color-mix(in srgb,currentColor 5%,transparent);
}
[data-testid="stTabs"] [role="tab"] {
    flex:1 0 auto; justify-content:center; min-height:44px; height:auto;
    margin:0; padding:.45rem .8rem; cursor:pointer; border-radius:10px;
    border:1px solid color-mix(in srgb,currentColor 25%,transparent);
    color:inherit; background:var(--st-background-color,transparent);
}
[data-testid="stTabs"] [role="tab"]:hover {
    background:color-mix(in srgb,#419c96 18%,var(--st-background-color,transparent));
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
    background:#20666b; color:white; border-color:#20666b;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {color:inherit;font-weight:750;}
[data-testid="stTabs"] [role="tab"]:focus-visible {
    outline:2px solid currentColor; outline-offset:-4px;
}
[data-testid="stTabs"] :is([data-baseweb="tab-highlight"],[data-baseweb="tab-border"]) {display:none;}
@media(max-width:640px) {
    [data-testid="stTabs"] [role="tablist"] {display:grid; grid-template-columns:repeat(2,minmax(0,1fr));}
    [data-testid="stTabs"] [role="tab"] {width:100%; min-width:0; padding-inline:.25rem;}
}
[data-testid="stVegaLiteChart"], [data-testid="stDataFrame"] {direction:ltr;}
[data-testid="stNumberInput"] input {direction:ltr;text-align:right;}
.ret-card .value {direction:ltr;text-align:right;}
[data-testid="stMain"] h1,[data-testid="stMain"] h3,.ret-card .value,.ret-header p {letter-spacing:normal!important;}
.st-key-observations {border-right:3px solid #5ea69d;border-left:0!important;}
[data-testid="stMainBlockContainer"] {max-width: 1280px; padding-top: 5rem;}
[data-testid="stMain"] h1 {font-size:clamp(2.15rem,4vw,3.8rem);letter-spacing:-.055em;line-height:1.04;}
[data-testid="stMain"] h3 {font-size:1.15rem;letter-spacing:-.025em;}
.ret-header {margin-bottom: .45rem;}
.ret-header p {font-size:.77rem;letter-spacing:.11em;text-transform:uppercase;font-weight:650;opacity:.76;margin:0 0 .45rem;}
.ret-header h1 {margin:0;padding:0;}
.ret-card {border:1px solid color-mix(in srgb,currentColor 18%,transparent);
           border-radius:16px;padding:1.05rem 1.25rem 1rem;min-height:145px;
           background:color-mix(in srgb,currentColor 3%,transparent);}
.ret-card.primary {background:#164f54;color:#fff;border-color:#164f54;}
.ret-card .label {font-weight:600;font-size:.88rem;margin:0;}
.ret-card .value {font-size:clamp(2rem,3.4vw,3.3rem);line-height:1.22;
                  font-weight:650;letter-spacing:-.055em;font-variant-numeric:tabular-nums;}
.ret-card .detail {font-size:.81rem;margin:.5rem 0 0;line-height:1.35;}
.ret-track {height:4px;background:color-mix(in srgb,currentColor 18%,transparent);
            border-radius:3px; margin:.6rem 0 0;overflow:hidden;}
.ret-track span {display:block;height:100%;background:currentColor;}
.primary .ret-track span {background:#97e3d6;}
.st-key-observations {border-left:3px solid #5ea69d;padding:.2rem 1rem;
                      background:color-mix(in srgb,currentColor 3%,transparent);}
@media(max-width:640px) {
    [data-testid="stMainBlockContainer"] {padding-top:4.7rem;}
    .ret-card {min-height:0;padding:.85rem 1rem;}
}
</style>
<header class="ret-header"><p>سبد مشتریان بانک</p><h1>تحلیل حفظ مشتری</h1></header>
""")

st.sidebar.selectbox(
    "زبان فایل‌های خروجی", ["fa", "en"], key="report_language",
    format_func={"fa": "فارسی", "en": "English"}.__getitem__,
    help="زبان عنوان ستون‌ها و دسته‌بندی‌های هر گزارش CSV را انتخاب کنید.",
)

with st.sidebar.expander("منبع داده"):
    uploaded = st.file_uploader("بارگذاری فایل مشتریان", type="csv",
                                help="فایل CSV با کدگذاری UTF-8 و یک ردیف برای هر مشتری.")
    st.caption("ستون‌های الزامی: country، active_member و churn. دو ستون آخر باید صفر یا یک باشند. "
               "ستون‌های اختیاری: age، tenure (سال)، products_number، credit_card، balance و credit_score.")
    st.caption(f"فایل فعلی: {uploaded.name if uploaded else DATA.name}")

try:
    if uploaded is None:
        customers, excluded = load_customers(DATA.stat().st_mtime_ns)
    else:
        customers, excluded = load_customers(None, uploaded.getvalue())
except (OSError, ValueError) as error:
    st.error(f"خطا در خواندن فایل {uploaded.name if uploaded else DATA.name}. خوانایی فایل و وجود این ستون‌ها را بررسی کنید: "
             f"country، active_member و churn. {error}")
    st.stop()

if excluded:
    st.warning(f"{excluded:,} ردیف به دلیل مقدار نامعتبر یا ناقص کشور، فعالیت یا ریزش کنار گذاشته شد.")
if customers.empty:
    st.info("هیچ ردیف معتبری در فایل وجود ندارد.")
    st.stop()

countries = sorted(customers["Country"].unique())
activities = [label for label in ACTIVITY.values() if label in customers["Activity"].unique()]
with st.sidebar:
    st.header("فیلتر مشتریان")
    selected_countries = st.multiselect("کشور", countries, default=countries)
    selected_activities = st.multiselect("وضعیت فعالیت", activities, default=activities)
    st.caption("فیلترها بر کارت‌ها، نمودارها و خروجی‌ها اعمال می‌شوند. نرخ مرجع بر پایهٔ کل رکوردهای معتبر است.")

filtered = refine_selection(customers,
    customers["Country"].isin(selected_countries)
    & customers["Activity"].isin(selected_activities)
)
if filtered.empty:
    st.info("مشتری‌ای با این شرایط پیدا نشد. دست‌کم یک کشور و یک وضعیت فعالیت انتخاب کنید یا فیلترها را تغییر دهید.")
    st.stop()

total = len(filtered)
churned = int(filtered["churn"].sum())
overall = customers["churn"].mean()
rate = churned / total
delta, _ = comparison(rate, overall)
coverage = total / len(customers)
card_data = [
    ("نرخ ریزش", f"{rate:.2%}", rate,
     f"{delta} · کل مشتریان: {overall:.2%}", "primary"),
    ("مشتریان خارج‌شده", f"{churned:,}", rate,
     f"{total - churned:,} مشتری باقی‌مانده", ""),
    ("مشتریان انتخاب‌شده", f"{total:,}", coverage,
     f"{coverage:.1%} از کل مشتریان", ""),
]
for column, (label, value, share, detail, style) in zip(st.columns(3), card_data):
    with column:
        st.html(f"""
        <section class="ret-card {style}" aria-label="{label}">
          <p class="label">{label}</p><div class="value">{value}</div>
          <div class="ret-track" aria-hidden="true"><span style="width:{share:.4%}"></span></div>
          <p class="detail">{detail}</p>
        </section>""")

combined = summarize(filtered, ["Country", "Activity"])
by_country = summarize(filtered, "Country")
by_activity = summarize(filtered, "Activity")
domain_max = min(1.0, max(overall, combined["Rate"].max(), 0.05) * 1.15)
scope = f"{total:,} مشتری در گروه انتخابی"
baseline_note = f"خط‌چین: نرخ ریزش کل مشتریان ({overall:.2%})"

with st.container(key="observations"):
    st.markdown("**یافته‌های کلیدی**")
    if churned and len(combined) > 1:
        largest = combined["Churned"].max()
        leading = combined.loc[combined["Churned"].eq(largest)]
        if len(leading) == 1:
            segment = leading.iloc[0]
            st.write(f"**{segment.Country} / {segment.Activity}** "
                     f"**{largest / churned:.1%}** از خروج‌های گروه انتخابی را دارد "
                     f"({largest:,} از {churned:,}). برای بررسی حجم خروج، از این گروه شروع کنید.")
        else:
            st.write(f"**{len(leading)} گروه** با **{largest:,} خروج** بیشترین تعداد خروج را دارند.")
    elif churned:
        st.write(f"هر **{churned:,}** خروج متعلق به تنها گروه انتخابی است.")
    else:
        st.write("در گروه انتخابی هیچ خروجی ثبت نشده است.")

    if len(by_activity) == 2:
        first, second = by_activity.iloc[0], by_activity.iloc[1]
        gap = (first.Rate - second.Rate) * 100
        if round(gap, 2):
            st.write(f"نرخ ریزش مشتریان **{first.Activity}** به اندازهٔ **{gap:.2f} واحد درصد** بیشتر از مشتریان "
                     f"{second.Activity} است ({first.Rate:.2%} در برابر {second.Rate:.2%}). "
                     "در ادامه می‌توانید این اختلاف را در هر کشور بررسی کنید.")
        else:
            st.write("نرخ ریزش مشتریان فعال و غیرفعال تا دو رقم اعشار یکسان است.")
    else:
        st.caption("برای مقایسه، هر دو وضعیت فعالیت را انتخاب کنید.")

geography, portfolio, explorer, cohorts, business, risks = st.tabs(
    ["کشور و فعالیت", "محصولات مشتریان", "کاوش گروه‌ها", "مقایسهٔ مشتریان", "گزارش‌های کسب‌وکار", "پایش ریسک"]
)
with geography:
    with st.container(border=True):
        segments = combined.assign(Segment=combined["Country"] + " / " + combined["Activity"])
        st.subheader(rate_title(segments, "Segment"))
        st.caption(f"نرخ ریزش به تفکیک کشور و فعالیت. نرخ مرجع {overall:.2%}. "
                   "آجری: بالاتر از مرجع، سبزآبی: پایین‌تر، خاکستری: برابر.")
        matrix = segments.assign(
            Tone=segments["Rate"].map(lambda value: comparison(value, overall)[1]),
            Gap=(segments["Rate"] - overall) * 100,
        )
        cells = alt.Chart(matrix).encode(
            x=alt.X("Activity:N", title=None, axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False)),
            y=alt.Y("Country:N", title=None, sort=by_country["Country"].tolist(),
                    axis=alt.Axis(ticks=False, domain=False)),
            tooltip=[tip("Country", "nominal"), tip("Activity", "nominal"), tip("Customers", format=","),
                     tip("Churned", format=","),
                     tip("Rate", format=".2%"),
                     alt.Tooltip("Gap:Q", title="اختلاف با نرخ کل (واحد درصد)", format="+.2f")],
        )
        tiles = cells.mark_rect(cornerRadius=6).encode(
            color=alt.Color("Tone:N", scale=None, legend=None),
            x=alt.X("Activity:N", title=None, scale=alt.Scale(paddingInner=.025),
                    axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False)),
            y=alt.Y("Country:N", title=None, sort=by_country["Country"].tolist(),
                    scale=alt.Scale(paddingInner=.08), axis=alt.Axis(ticks=False, domain=False)),
        )
        rates = cells.mark_text(color="white", fontSize=15, fontWeight="bold").encode(
            text=alt.Text("Rate:Q", format=".2%")
        )
        show_chart((tiles + rates).properties(height=40 + 46 * len(by_country)))

    country_col, activity_col = st.columns(2)
    for column, summary, group, context in [
        (country_col, by_country, "Country", "به تفکیک کشور"),
        (activity_col, by_activity, "Activity", "به تفکیک وضعیت فعالیت"),
    ]:
        with column, st.container(border=True):
            st.subheader(rate_title(summary, group))
            st.caption(f"{context} · {scope} · {baseline_note}")
            show_chart(rate_chart(summary, group, overall, domain_max))

    if len(by_country) > 1:
        counts = by_country.sort_values("Churned", ascending=False, kind="stable")
        maximum = counts["Churned"].max()
        leaders = counts.loc[counts["Churned"].eq(maximum), "Country"].tolist()
        if not maximum:
            title = "در کشورهای انتخابی خروجی ثبت نشده است"
        elif len(leaders) == 1:
            title = f"سهم {leaders[0]} از خروج‌ها: {maximum / churned:.1%}"
        else:
            title = f"{len(leaders)} کشور با {maximum:,} خروج مشترکاً در رتبه اول هستند"
        st.subheader(title)
        st.caption(f"{scope} · تعداد مشتریان خارج‌شده به تفکیک کشور")
        count_chart = alt.Chart(counts).mark_bar(cornerRadiusEnd=3, size=17).encode(
            y=alt.Y("Country:N", title=None, sort=counts["Country"].tolist()),
            x=alt.X("Churned:Q", title="مشتریان خارج‌شده", axis=alt.Axis(format="d", tickMinStep=1)),
            color=alt.condition(alt.datum.Churned == maximum, alt.value(ACCENT), alt.value(NEUTRAL)),
            tooltip=[tip("Country", "nominal"), tip("Churned", format=","),
                     tip("Customers", format=","),
                     alt.Tooltip("Rate:Q", title="نرخ ریزش", format=".2%")],
        ).properties(height=75 + 36 * len(counts))
        show_chart(count_chart)


    paired = combined.pivot(index="Country", columns="Activity", values="Rate").reindex(
        columns=["غیرفعال", "فعال"]
    ).dropna()
    if not paired.empty:
        gaps = (paired["غیرفعال"] - paired["فعال"]) * 100
        st.write(f"ریزش مشتریان غیرفعال در **{(gaps > 0).sum()} کشور از "
                 f"{len(gaps)} کشور** دارای هر دو گروه بیشتر است. اختلاف نرخ ریزش "
                 f"(غیرفعال منهای فعال) از **{gaps.min():+.2f}** "
                 f"تا **{gaps.max():+.2f} واحد درصد** است.")

with portfolio:
    holdings = summarize(filtered.dropna(subset=["Products"]), "Products")
    if holdings.empty:
        st.info("تعداد محصولات مشتریان این گروه در دسترس نیست.")
    else:
        holdings["Holding"] = holdings["Products"].map(
            lambda n: f"{int(n)} محصول"
        )
        known = int(holdings["Customers"].sum())
        known_losses = int(holdings["Churned"].sum())
        st.subheader(rate_title(holdings, "Holding"))
        st.caption(f"تعداد محصولات برای {known:,} نفر از {total:,} مشتری انتخابی مشخص است. "
                   f"{baseline_note}. با نگه‌داشتن نشانگر روی نمودار، تعداد مشتریان هر گروه را ببینید.")
        show_chart(rate_chart(holdings, "Holding", overall,
                                   min(1.0, max(0.05, overall, holdings["Rate"].max()) * 1.15)))
        for row in holdings.loc[holdings["Rate"].eq(holdings["Rate"].max())].itertuples():
            st.write(f"**{row.Holding.capitalize()}**: {int(row.Churned):,} خروج از "
                     f"{int(row.Customers):,} مشتری ({row.Rate:.2%}).")
        if known_losses:
            most = holdings.loc[holdings["Churned"].eq(holdings["Churned"].max())]
            labels = ", ".join(most["Holding"])
            count = int(most["Churned"].iloc[0])
            share = count / known_losses
            st.write(f"**اولویت بررسی بر اساس تعداد خروج** · {labels} "
                     f"({'هر کدام ' if len(most) > 1 else ''}{count:,} خروج، "
                     f"{share:.1%} از خروج‌های دارای تعداد محصول مشخص). پیش از طراحی پیشنهاد حفظ مشتری، "
                     "دلیل خروج این گروه را بررسی کنید.")

with explorer:
    segment_explorer(filtered)
with cohorts:
    cohort_comparison(customers, filtered)

with business:
    business_reports(filtered)

with risks:
    risk_monitor(filtered, overall)

with st.expander("جزئیات گروه‌ها و دریافت فایل"):
    display = combined.rename(columns={"Activity": "وضعیت فعالیت", "Rate": "نرخ ریزش"})
    show_table(
        display.assign(**{"نرخ ریزش": display["نرخ ریزش"].map("{:.2%}".format)}).rename(columns=fa),
        column_config={fa("Customers"): st.column_config.NumberColumn(format="localized", alignment="right"),
                       fa("Churned"): st.column_config.NumberColumn(format="localized", alignment="right")},
    )
    download_report("دریافت جزئیات گروه‌ها", combined.rename(columns={"Rate": "Churn rate"}), "churn-by-segment.csv")

with st.expander("راهنمای محاسبه و مقایسه"):
    st.write("نرخ ریزش از تقسیم تعداد مشتریان خارج‌شده بر تعداد مشتریان دارای داده معتبر "
             "در گروه انتخابی به دست می‌آید. نرخ مرجع شامل این گروه است و "
             "بر اساس تعداد مشتریان محاسبه می‌شود. اختلاف نرخ‌ها برحسب واحد درصد نمایش داده می‌شود.")
    st.write("این فایل وضعیت مشتریان را در یک مقطع نشان می‌دهد. "
             "مقایسهٔ دوره‌ها به تاریخ مشاهده و مقایسه با هدف یا صنعت "
             "به مرجع معتبر نیاز دارد.")





