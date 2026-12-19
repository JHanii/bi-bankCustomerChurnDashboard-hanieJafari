"""Shared Streamlit rendering for Persian charts and tables."""

import streamlit as st


def show_table(frame, *, column_config=None):
    columns = {name: st.column_config.Column(alignment="right") for name in frame.columns}
    columns.update(column_config or {})
    st.dataframe(frame, column_config=columns, column_order=list(reversed(frame.columns)),
                 hide_index=True, width="stretch")


def show_chart(chart):
    chart = (chart.configure_axis(labelFont="Vazirmatn", titleFont="Vazirmatn")
             .configure_legend(labelFont="Vazirmatn", titleFont="Vazirmatn")
             .configure_text(font="Vazirmatn"))
    st.altair_chart(chart, width="stretch")
