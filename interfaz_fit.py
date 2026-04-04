#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Interfaz web local para convertir y editar actividades FIT."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from csv_a_fit import build_fit_from_rows, read_csv_loose
from fit_a_csv import read_fit_messages, write_csv_all_messages, write_csv_per_message
from fit_tool.profile.profile_type import Sport


st.set_page_config(page_title="FIT Manager", page_icon="🚴", layout="wide")

SPORT_MAP = {
    "cycling": Sport.CYCLING,
    "running": Sport.RUNNING,
    "other": Sport.GENERIC,
}


def convert_fit_to_csv(input_fit: str, output_dir: str, one_file: bool) -> tuple[bool, str]:
    """Convierte FIT a CSV y devuelve estado y mensaje."""
    try:
        if not input_fit or not os.path.isfile(input_fit):
            return False, "La ruta del FIT no existe."

        messages = read_fit_messages(input_fit)
        if not messages:
            return False, "No se encontraron mensajes en el FIT."

        write_csv_per_message(output_dir, messages)
        if one_file:
            write_csv_all_messages(output_dir, messages)

        msg_types = ", ".join(sorted(messages.keys()))
        return True, f"Exportacion completada en: {os.path.abspath(output_dir)}\nMensajes: {msg_types}"
    except Exception as exc:
        return False, f"Error al convertir FIT a CSV: {exc}"


def convert_csv_to_fit(input_csv: str, output_fit: str, sport_key: str, distance_km: bool) -> tuple[bool, str]:
    """Convierte CSV a FIT y devuelve estado y mensaje."""
    try:
        if not input_csv or not os.path.isfile(input_csv):
            return False, "La ruta del CSV no existe."

        output_dir = os.path.dirname(output_fit)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

        header, rows = read_csv_loose(input_csv)
        fit_file, info = build_fit_from_rows(
            header,
            rows,
            SPORT_MAP[sport_key],
            assume_distance_km=distance_km,
        )
        fit_file.to_file(output_fit)

        msg = (
            f"FIT generado en: {os.path.abspath(output_fit)}\n"
            f"Puntos: {info['points']}\n"
            f"Duracion (s): {info['duration_s']:.1f}\n"
            f"Distancia (m): {info['distance_m']:.2f}"
        )
        return True, msg
    except Exception as exc:
        return False, f"Error al convertir CSV a FIT: {exc}"


def load_csv_for_edit(csv_path: str) -> tuple[pd.DataFrame | None, str]:
    """Carga un CSV en DataFrame para edicion."""
    try:
        if not csv_path or not os.path.isfile(csv_path):
            return None, "La ruta del CSV no existe."
        df = pd.read_csv(csv_path)
        return df, "CSV cargado."
    except Exception as exc:
        return None, f"No se pudo cargar el CSV: {exc}"


def save_csv(df: pd.DataFrame, csv_path: str) -> tuple[bool, str]:
    """Guarda el DataFrame editado."""
    try:
        if not csv_path:
            return False, "Debes indicar una ruta de CSV."
        output_dir = os.path.dirname(csv_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        df.to_csv(csv_path, index=False)
        return True, f"CSV guardado en: {os.path.abspath(csv_path)}"
    except Exception as exc:
        return False, f"No se pudo guardar el CSV: {exc}"


st.title("FIT Manager")
st.caption("Interfaz para convertir FIT a CSV, editar datos y reconstruir FIT")

with st.sidebar:
    st.header("Configuracion")
    sport_key = st.selectbox("Deporte", ["cycling", "running", "other"], index=0)
    distance_km = st.checkbox("La columna distance esta en km", value=False)
    st.info("Recomendado: editar salida_csv/record.csv para ajustar potencia, ritmo, FC o cadencia.")

col1, col2 = st.columns(2)

with col1:
    st.subheader("1) FIT a CSV")
    fit_input = st.text_input("Ruta FIT origen", value="entrada/471845620200538213.fit")
    out_csv_dir = st.text_input("Carpeta de salida CSV", value="salida_csv")
    one_file = st.checkbox("Generar all_messages.csv", value=True)

    if st.button("Convertir FIT a CSV", type="primary"):
        ok, msg = convert_fit_to_csv(fit_input, out_csv_dir, one_file)
        if ok:
            st.success(msg)
        else:
            st.error(msg)

    st.divider()

    st.subheader("2) Editar CSV")
    csv_edit_path = st.text_input("Ruta CSV a editar", value="salida_csv/record.csv")

    if "editable_df" not in st.session_state:
        st.session_state.editable_df = None

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Cargar CSV"):
            df, msg = load_csv_for_edit(csv_edit_path)
            if df is not None:
                st.session_state.editable_df = df
                st.success(msg)
            else:
                st.error(msg)
    with c2:
        if st.button("Guardar cambios"):
            if st.session_state.editable_df is None:
                st.warning("Primero carga un CSV.")
            else:
                ok, msg = save_csv(st.session_state.editable_df, csv_edit_path)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    if st.session_state.editable_df is not None:
        st.session_state.editable_df = st.data_editor(
            st.session_state.editable_df,
            use_container_width=True,
            num_rows="dynamic",
            hide_index=True,
        )

with col2:
    st.subheader("3) CSV a FIT")
    csv_input = st.text_input("Ruta CSV origen", value="salida_csv/record.csv")
    fit_output = st.text_input("Ruta FIT salida", value="salida_fit/fusion.fit")

    if st.button("Generar FIT", type="primary"):
        ok, msg = convert_csv_to_fit(csv_input, fit_output, sport_key, distance_km)
        if ok:
            st.success(msg)
            if os.path.isfile(fit_output):
                size_kb = Path(fit_output).stat().st_size / 1024
                st.caption(f"Tamano del FIT: {size_kb:.1f} KB")
        else:
            st.error(msg)

st.divider()
st.markdown(
    """
### Ejecucion
1. Instala dependencias: `pip install -r requirements.txt`
2. Lanza la interfaz: `streamlit run interfaz_fit.py`
3. Abre la URL local que muestra Streamlit en tu navegador.
"""
)
