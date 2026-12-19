"""CSV report language settings and download controls."""

import streamlit as st

from persian import csv_fa


ENGLISH_VALUES = {
    "Risk status": {"بالاتر از مرجع": "Above baseline", "شامل نرخ مرجع": "Interval includes baseline",
                    "پایین‌تر از مرجع": "Below baseline"},
    "Country": {"آلمان": "Germany", "فرانسه": "France", "اسپانیا": "Spain"},
    "Activity": {"فعال": "Active", "غیرفعال": "Inactive"},
    "Age band": {"زیر ۲۵ سال": "Under 25"},
    "Tenure": {"کمتر از ۲ سال": "Under 2 years", "۲ تا ۴ سال": "2-4 years",
               "۵ تا ۹ سال": "5-9 years", "۱۰ سال و بیشتر": "10+ years"},
    "Card ownership": {"بدون کارت": "No card", "دارای کارت": "Has card"},
    "Balance status": {"صفر": "Zero", "مثبت": "Positive", "منفی": "Negative"},
    "Group": {"گروه انتخابی": "Selected customers", "سایر مشتریان": "Remaining customers"},
}


def report_csv(frame, language):
    if language == "fa":
        return csv_fa(frame)
    output = frame.copy()
    for field in output.columns:
        if field in ENGLISH_VALUES or field == "Products":
            mapping = {"نامشخص": "Unknown", **ENGLISH_VALUES.get(field, {})}
            output[field] = output[field].replace(mapping)
    return output.to_csv(index=False).encode("utf-8-sig")


def download_report(label, frame, filename):
    language = st.session_state.get("report_language", "fa")
    stem = filename.removesuffix(".csv")
    st.download_button(label, report_csv(frame, language), f"{stem}-{language}.csv",
                       "text/csv", on_click="ignore")
