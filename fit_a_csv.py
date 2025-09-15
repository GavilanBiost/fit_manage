#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convierte un archivo .FIT a CSVs con todos los mensajes y campos.
- Crea un CSV por tipo de mensaje (record, lap, event, session, etc.).
- Opcionalmente, genera un CSV único con todos los mensajes (--one-file).
- Incluye developer fields si existen.
Compatible con distintas versiones de fitdecode.
"""

import argparse # Manejo de argumentos de línea de comandos
import csv # Lectura y escritura de archivos CSV
import os # Operaciones del sistema de archivos
from collections import defaultdict, OrderedDict # Estructuras de datos útiles

import fitdecode # type: ignore # Biblioteca para leer y procesar archivos FIT


def read_fit_messages(fit_path: str) -> dict[str, list[OrderedDict]]:
    """
    Lee el FIT y devuelve:
      - messages_by_name: dict[str, list[OrderedDict]]
        donde cada dict es una fila con todos los campos del mensaje.
    """
    # Crear un diccionario para agrupar mensajes por su nombre:
    messages_by_name = defaultdict(list)
    # Leer el archivo FIT:
    with fitdecode.FitReader(fit_path) as fr:
        # Iterar sobre todos los frames (mensajes) en el FIT:
        for frame in fr:
            # Procesar mensajes de datos:
            if not isinstance(frame, fitdecode.records.FitDataMessage):
                continue
            # Extraer el nombre del mensaje y preparar una fila:
            msg_name = frame.name
            row = OrderedDict()

            # Metadatos útiles
            row["_message"] = msg_name
            row["_local_mesg_num"] = frame.local_mesg_num
            row["_timestamp"] = None

            # Campos normales
            for f in frame.fields:
                name = f.name
                val = f.value
                if name == "timestamp" and row["_timestamp"] is None:
                    row["_timestamp"] = val
                if isinstance(val, (list, tuple)):
                    val = "|".join([str(x) for x in val])
                row[name] = val

            # Developer fields (opcional si existen):
            dev_fields = getattr(frame, "dev_fields", None)
            # Si existe...
            if dev_fields:
                for df in dev_fields:
                    #...obtener el nombre y si no tiene, crear uno:
                    dname = getattr(df, "name", None) or f"dev_{getattr(
                        df, 'field_idx', 'x')}"
                    dval = getattr(df, "value", None)
                    # Si es lista o tupla, convertir a string...
                    if isinstance(dval, (list, tuple)):
                        #... uniéndolos con "|"
                        dval = "|".join([str(x) for x in dval])
                    row[dname] = dval
            # Añadir la fila al diccionario bajo el nombre del mensaje:
            messages_by_name[msg_name].append(row)

    return messages_by_name


def write_csv_per_message(out_dir: str, messages_by_name: dict[str, list[OrderedDict]], dialect="excel"):
    """
    Guarda un CSV por cada tipo de mensaje en out_dir.
    Pide:
        - out_dir: directorio donde guardar los CSV
        - messages_by_name: dict (como el que devuelve read_fit_messages())
        - dialect: CSV (por defecto "excel", que usa comas como separador, pero
        puede ser "excel-tab", etc.)
    """
    # Crear el directorio de salida si no existe:
    os.makedirs(out_dir, exist_ok=True)

    # Iterar sobre cada tipo de mensaje y sus filas:
    for msg_name, rows in messages_by_name.items():
        # Si no hay filas, saltar:
        if not rows:
            continue
        # Unir todas las claves de todos los diccionarios de ese mensaje
        # manteniendo el orden y evitando duplicados:
        fieldnames = OrderedDict()
        for r in rows:
            for k in r.keys():
                fieldnames[k] = True
        # Convertir a lista:
        fieldnames = list(fieldnames.keys())

        # Guardar el CSV:
        out_path = os.path.join(out_dir, f"{msg_name}.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, dialect=dialect)
            w.writeheader()
            # Escribir cada fila, asegurando que todas las claves estén
            # presentes. Si falta alguna, poner cadena vacía:
            for r in rows:
                w.writerow({k: r.get(k, "") for k in fieldnames})


def write_csv_all_messages(out_dir: str, messages_by_name: dict[str, list[OrderedDict]], 
                           filename="all_messages.csv", dialect="excel"):
    """
    Guarda un único CSV con todos los mensajes en out_dir/filename.
    Pide:
        - out_dir: directorio donde guardar el CSV
        - messages_by_name: dict (como el que devuelve read_fit_messages())
        - filename: nombre del archivo CSV (por defecto "all_messages.csv")
        - dialect: CSV (por defecto "excel", que usa comas como separador, pero
        puede ser "excel-tab", etc.)
    """
    # Crear el directorio de salida si no existe:
    os.makedirs(out_dir, exist_ok=True)
    # Unir todas las claves de todos los diccionarios de todos los mensajes
    # manteniendo el orden y evitando duplicados:
    fieldnames = OrderedDict()
    rows_all = []
    for _, rows in messages_by_name.items():
        for r in rows:
            for k in r.keys():
                fieldnames[k] = True
            rows_all.append(r)
    # Convertir a lista:
    fieldnames = list(fieldnames.keys())

    # Guardar el CSV:
    out_path = os.path.join(out_dir, filename)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, dialect=dialect)
        w.writeheader()
        # Escribir cada fila, asegurando que todas las claves estén
        # presentes. Si falta alguna, poner cadena vacía:
        for r in rows_all:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def main():
    ap = argparse.ArgumentParser(description="Convierte un archivo .FIT a CSV "
                                 "(todos los mensajes y campos).")
    ap.add_argument("-i", "--input", required=True, 
                    help="Ruta del archivo .FIT")
    ap.add_argument("-o", "--outdir", default="fit_csv_export", 
                    help="Directorio de salida para los CSV")
    ap.add_argument("--one-file", action="store_true",
                    help="Además genera un único CSV con todos los mensajes "
                    "(all_messages.csv)")
    args = ap.parse_args()

    try:
        msgs = read_fit_messages(args.input)
    except fitdecode.FitHeaderError as e:
        print(f"Archivo FIT inválido o corrupto (cabecera): {e}")
        return
    except fitdecode.FitCRCError as e:
        print(f"Error de CRC al leer el FIT (archivo dañado): {e}")
        return

    if not msgs:
        print("No se encontraron mensajes de datos en el FIT.")
        return

    write_csv_per_message(args.outdir, msgs)
    if args.one_file:
        write_csv_all_messages(args.outdir, msgs)

    print(f"Exportación lista en: {os.path.abspath(args.outdir)}")
    print("Tipos de mensaje exportados:", ", ".join(sorted(msgs.keys())))


if __name__ == "__main__":
    main()
