"""Persian display labels shared by charts, controls and tables."""

import altair as alt


LABELS = {
    "Retained": "مشتریان باقی‌مانده", "Risk status": "وضعیت ریسک گروه",
    "Lower bound (%)": "حد پایین بازه (درصد)", "Upper bound (%)": "حد بالای بازه (درصد)",
    "Portfolio churn (%)": "نرخ ریزش کل مشتریان (درصد)", "Share (%)": "سهم (درصد)",
    "Median balance": "میانهٔ ماندهٔ حساب", "Known balance": "تعداد مقادیر معتبر ماندهٔ حساب",
    "Median credit score": "میانهٔ امتیاز اعتباری", "Known credit score": "تعداد مقادیر معتبر امتیاز اعتباری",
    "Country": "کشور", "Activity": "فعالیت حساب", "Products": "تعداد محصولات",
    "Age band": "بازهٔ سنی", "Tenure": "سابقهٔ مشتری", "Card ownership": "مالکیت کارت",
    "Balance status": "وضعیت مانده", "Balance": "ماندهٔ حساب", "Credit score": "امتیاز اعتباری",
    "None": "بدون تفکیک بیشتر", "Customers": "تعداد مشتریان", "Departures": "تعداد خروج",
    "Churned": "مشتریان خارج‌شده", "Churn (%)": "ریزش (درصد)", "Gap (pp)": "اختلاف (واحد درصد)",
    "Share of departures (%)": "سهم از خروج‌ها (درصد)", "Group": "گروه",
    "Holding": "تعداد محصولات", "Segment": "گروه مشتریان", "Rate": "نرخ ریزش",
    "Fraction": "سهم یا نرخ", "Audience": "تعداد مخاطبان", "Cost per contact": "هزینه هر تماس",
    "Contribution per save": "حاشیه مشارکت هر مشتری حفظ‌شده", "Campaign spend": "هزینه کل کمپین",
    "Break-even additional customers": "مشتری اضافه لازم برای سربه‌سر شدن",
    "Change (pp)": "تغییر (واحد درصد)", "Difference (pp)": "اختلاف (واحد درصد)",
    "Baseline": "نرخ مرجع", "Reference": "مقایسه با مرجع", "Gap": "اختلاف با نرخ کل",
    "Departure share": "سهم از تعداد خروج", "Balance share": "سهم از مانده",
    "Departing balance": "ماندهٔ مشتریان خارج‌شده", "Observed": "مشاهده‌شده",
    "Common age mix": "با ترکیب سنی یکسان", "Churn rate": "نرخ ریزش",
    "Smallest age group": "اندازهٔ کوچک‌ترین گروه سنی", "Measure": "شاخص",
    "Pooled age weight (%)": "وزن گروه سنی (درصد)", "Account activity": "وضعیت فعالیت",
}


def fa(name):
    return LABELS.get(name, name)


def csv_fa(frame):
    return frame.rename(columns=fa).to_csv(index=False).encode("utf-8-sig")


def tip(field, kind="quantitative", **options):
    return alt.Tooltip(field=field, type=kind, title=fa(field), **options)
