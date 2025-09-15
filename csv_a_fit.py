#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convierte un archivo CSV a .FIT (Flexible and Interoperable Data Transfer).

- Acepta CSV con separador ';' o ','.
- Mapea columnas flexibles: timestamp/time/datetime, position_lat/long/lat/lon,
altitude/elevation/alt, distance, speed, heart_rate/hr, cadence/cad, 
power/watts, temperature/temp.
- Unidades FIT esperadas:
    * timestamp: milisegundos desde UNIX epoch (automáticamente).
    * position_lat/position_long: SEMICIRCLES (desde grados decimales).
    * distance: metros (si tu CSV está en km, usa --distance-km).
    * speed: m/s (si parece km/h, convertimos a m/s automáticamente).
- Crea mensajes: FileId (ACTIVITY) → Event START → Records → Event STOP → 
Lap → Session.
"""

import argparse
import csv
import os
import re
from datetime import datetime, timezone, timedelta
from collections import OrderedDict

from fit_tool.fit_file_builder import FitFileBuilder
from fit_tool.profile.messages.file_id_message import FileIdMessage
from fit_tool.profile.messages.event_message import EventMessage
from fit_tool.profile.messages.lap_message import LapMessage
from fit_tool.profile.messages.session_message import SessionMessage
from fit_tool.profile.messages.record_message import RecordMessage
from fit_tool.profile.profile_type import FileType, Manufacturer, Sport, Event, EventType


def sniff_delimiter(path: str) -> str:
    """
    Detecta si el CSV usa ',' o ';' como separador. Lee las primeras 5 líneas y
    cuenta ocurrencias.
    Pide:
        - path: ruta al archivo CSV
    Devuelve:
        - delimitador: ',' o ';' (por defecto ',')
    """
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        head = "".join(f.readline() for _ in range(5))
    return ";" if head.count(";") >= head.count(",") else ","


def clean_row(row: list[str]) -> list[str | None]:
    """Limpia una fila de CSV:
      - convierte cadenas vacías a None
      - elimina espacios alrededor
    Pide:
        - row: lista de cadenas (una fila del CSV)
    Devuelve:
        - lista de cadenas o None (limpia)
    """
    # limpiar cada celda o dejar como None:
    return [
        None if (c is None or str(c).strip() == "") 
        else str(c).strip() for c in row
        ]


def looks_like_header(cells: list[str | None]) -> bool:
    """
    Heurística para detectar si una fila parece un header:
      - al menos 2 de las palabras clave en las celdas
      - no es una línea de sólo separadores (ej: ";;;" o ",,,")
      Pide:
        - cells: lista de cadenas o None (una fila del CSV)
      Devuelve:
        - True si parece un header, False si no.
    """
    # unir todo en minúsculas o dejar como cadena vacía:
    joined = ",".join([(c or "").lower() for c in cells])
    # contar cuántas palabras clave aparecen:
    keys = ["timestamp", "time", "date_time", "datetime",
            "position_lat", "position_long", "latitude", "longitude",
            "altitude", "elevation", "distance", "speed",
            "heart_rate", "hr", "cadence", "cad", "power", "watts", 
            "temperature", "temp"]
    # contar cuántas palabras clave aparecen:
    score = sum(1 for k in keys if k in joined)
    # debe haber al menos 2 y no ser sólo separadores:
    return score >= 2 and not re.fullmatch(r"[;, ]*", joined)


def read_csv_loose(path: str) -> tuple[list[str], list[list[str]]]:
    """
    Lee un CSV con formato flexible:
      - detecta delimitador (',' o ';')
      - detecta si hay header o no
      - limpia filas (cadenas vacías a None, espacios)
      - ignora filas vacías o de sólo separadores
      - normaliza número de columnas (añade None o recorta)
    Pide:
      - path: ruta al archivo CSV
    Devuelve:
      - header: lista de nombres de columnas
      - rows: lista de filas (cada fila es una lista de valores)
    """
    # detectar delimitador:
    delim = sniff_delimiter(path)
    # Rellenar con la primera fila que sea cabecera:
    header = None
    rows = []
    # leer el CSV. Forzar encoding utf-8 y errors ignore:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        r = csv.reader(f, delimiter=delim)
        for raw in r:
            # limpiar fila:
            row = clean_row(raw)
            # ignorar filas vacías o de sólo None:
            if not row or all(c is None for c in row):
                continue
            # si no hay header aún, ver si esta fila parece header:
            if header is None and looks_like_header(row):
                # rellenar cabecera:
                header = [c or "" for c in row]
                continue
            # si no hay header aún...
            if header is None:
                # ignora líneas de sólo separadores
                joined = "".join(c or "" for c in row)
                if re.fullmatch(r"[;, ]*", joined):
                    continue
                # crear cabecera genérica:
                header = [f"col{i}" for i in range(len(row))]
            # normalizar tamaño
            if len(row) < len(header):
                row += [None] * (len(header) - len(row))
            elif len(row) > len(header):
                row = row[:len(header)]
            rows.append(row)
    # Asegurar que siempre devolvemos una lista (no None) para header
    return header or [], rows


def map_columns(header: list[str]) -> dict[str, int | None]:
    """
    Mapea los nombres de las columnas a sus índices en la fila.
    Pide:
        - header: lista de nombres de columnas (strings)
    Devuelve:
        - dict: claves: "time", "lat", "lon", "alt", "dist", "speed", "hr", 
        "cad", "pow", "temp" y valores: índice de la columna o None
    """
    # normalizar nombres (minúsculas, sin espacios):
    norm = [(h or "").strip().lower() for h in header]

    # función auxiliar para buscar índice de la primera coincidencia:
    def idx(*names: str) -> int | None:
        # buscar en orden la primera coincidencia:
        for n in names:
            if n in norm:
                return norm.index(n)
        return None

    return {
        "time": idx("timestamp", "time", "date_time", "datetime"),
        "lat": idx("position_lat", "lat", "latitude", "latitude_degrees"),
        "lon": idx("position_long", "lon", "longitude", "longitude_degrees"),
        "alt": idx("altitude", "alt", "elevation", "elev"),
        "dist": idx("distance", "distance_m", "dist", "distance_meters"),
        "speed": idx("speed", "velocity", "velocidad"),
        "hr": idx("heart_rate", "hr", "bpm", "heart rate"),
        "cad": idx("cadence", "cad"),
        "pow": idx("power", "watts", "w"),
        "temp": idx("temperature", "temp"),
    }


def to_float(x: str | float | None) -> float | None:
    """
    Convierte a float, aceptando tanto '.' como ',' como separador decimal. Si
    no puede, devuelve None.
    Pide:
        - x: cadena o float o None
    Devuelve:
        - float o None
    """
    if x is None:
        return None
    try:
        return float(str(x).replace(",", "."))
    except Exception:
        return None


def parse_timestamp(value: str | float | None) -> datetime | None: 
    """
    Intenta convertir value (str/float/None) a un datetime en UTC “naive” (sin
    tzinfo). Si no puede, devuelve None

    Pide:
        - value: cadena o float o None
    Devuelve:
        - datetime (naive UTC) o None
    """
    # manejar None:
    if value is None:
        return None
    # convertir a cadena y limpiar espacios:
    s = str(value).strip()
    # lista de formatos a probar:
    fmts = ["%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
            "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S",]
    # tratar sufijo Z como UTC
    s = s.replace("Z", "+0000")
    # probar cada formato:
    for fmt in fmts:
        try:
            # intentar parsear la fecha
            dt = datetime.strptime(s, fmt)
            # si tiene tzinfo, convertir a UTC y quitar tzinfo
            if dt.tzinfo:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt
        except Exception:
            continue
    # Si no encaja con ningún formato, intentar interpretar como número:
    try:
        v = float(s)
        # heurística: si es un número muy grande, puede ser milisegundos o
        # nanosegundos desde epoch
        if v > 1e12:
            v = v / 1000.0
        if v > 1e10:
            dt = datetime.fromtimestamp(v / 1000.0, tz=timezone.utc).replace(
                tzinfo=None)
        else:        
            dt = datetime.fromtimestamp(v, tz=timezone.utc).replace(
                tzinfo=None)
        return dt
    except Exception:
        return None


def speed_to_m_s(v: float | None) -> float | None:
    """
    Convierte velocidad a m/s. Si parece km/h (valores típicos > 25), convierte
    a m/s
    Pide:
        - v: valor de velocidad
    Devuelve:
        - velocidad en m/s
    """
    # Si no hay valor, devolver None:
    if v is None:
        return None
    # heurística: si parece km/h (valores típicos > 25), convertir a m/s
    return v / 3.6 if v > 25 else v


def deg_to_semicircles(deg: float) -> int:
    """
    Convierte grados decimales a semicircles
    1 semicircle = 180 / 2^31 grados
    Pide:
        - deg: grados decimales
    Devuelve:
        - semicircles
    """
    return int(deg * (2**31 / 180.0))


def datetime_to_ms(dt: datetime) -> int:
    """
    Milisegundos desde UNIX epoch (UTC)
    Pide:
        - dt: datetime (naive UTC)
    Devuelve:
        - milisegundos desde 1970-01-01 00:00:00 UTC
    """
    return round((dt - datetime(1970, 1, 1)).total_seconds() * 1000)


def build_fit_from_rows(header: list[str], rows: list[list[str]],
                        sport: Sport, assume_distance_km: bool) -> tuple[FitFileBuilder, dict]:
    """
    Construye un FitFileBuilder a partir de filas de CSV ya leídas y parseadas.
    Pide:
        - header: lista de nombres de columnas
        - rows: lista de filas (cada fila es una lista de valores)
        - sport: Sport (deporte para la sesión FIT)
        - assume_distance_km: si True, la columna distance se interpreta como km
          (no metros)
    Devuelve:
        - fit_file: FitFileBuilder listo para escribir
        - info: dict con información de la actividad (puntos, inicio, fin,
          distancia_m, duración_s)
    """
    # Mapear las columnas:
    col = map_columns(header)

    # Normalizar filas a dicts con claves fijas:
    recs = []
    for row in rows:
        # función auxiliar para obtener valor de columna por clave:
        def pick(k):
            i = col[k]
            return row[i] if i is not None and i < len(row) else None

        # extraer y convertir valores:
        t = parse_timestamp(pick("time"))
        lat = to_float(pick("lat"))
        lon = to_float(pick("lon"))
        alt = to_float(pick("alt"))
        dist = to_float(pick("dist"))
        # si se asume km, convertir a m:
        if assume_distance_km and dist is not None:
            dist = dist * 1000.0
        spd = speed_to_m_s(to_float(pick("speed")))
        hr = to_float(pick("hr"))
        cad = to_float(pick("cad"))
        pw = to_float(pick("pow"))
        tmp = to_float(pick("temp"))

        # ignorar filas sin datos útiles:
        if not any([t, lat, lon, alt, dist, spd, hr, cad, pw, tmp]):
            continue

        # añadir registro:
        recs.append({"t": t, "lat": lat, "lon": lon, "alt": alt, "dist": dist,
                     "spd": spd, "hr": hr, "cad": cad, "pw": pw, "tmp": tmp
                     })

    # Si no hay registros útiles, error:
    if not recs:
        raise ValueError("No se pudieron extraer datos útiles del CSV.")

    # Si faltan timestamps, generar una serie a 1 s:
    if not any(r["t"] is not None for r in recs):
        # generar timestamps empezando ahora, a 1 s de intervalo:
        start = datetime.now(timezone.utc).replace(tzinfo=None)
        # asignar tiempos:
        for i, r in enumerate(recs):
            r["t"] = start + timedelta(seconds=i)
    else:
        # completar tiempos faltantes con +1 s y ordenar por tiempo
        if recs[0]["t"] is None:
            # buscar primer tiempo no None:
            j = next((k for k, rr in enumerate(recs) 
                      if rr["t"] is not None), 0)
            # usar ese como base, o ahora si no hay ninguno:
            base = recs[j]["t"] or datetime.now(
                timezone.utc).replace(tzinfo=None)
            # asignar tiempos hacia atrás:
            recs[0]["t"] = base
        # asignar tiempos hacia adelante:
        for i in range(1, len(recs)):
            # si falta tiempo, asignar +1 s desde el anterior:
            if recs[i]["t"] is None:
                # asignar +1 s desde el anterior:
                recs[i]["t"] = recs[i - 1]["t"] + timedelta(seconds=1)
        # ordenar por tiempo:
        recs.sort(key=lambda r: r["t"])

    # tiempos de inicio y fin en ms:
    start_dt = recs[0]["t"]
    end_dt = recs[-1]["t"]
    start_ms = datetime_to_ms(start_dt)
    end_ms = datetime_to_ms(end_dt)

    # Construcción FIT
    builder = FitFileBuilder(auto_define=True, min_string_size=50)

    # File ID (requerido): identifica el archivo
    m = FileIdMessage()
    # Inicializar como actividad:
    m.type = FileType.ACTIVITY
    # cambiar a código del fabricante si se quiere. Algunas implementaciones
    # usan Manufacturer.DEVELOPMENT directamente; otras piden el .value. Lo
    # importante es que acabe siendo el entero correcto
    m.manufacturer = Manufacturer.DEVELOPMENT.value
    # usar un product arbitrario
    m.product = 0
    m.time_created = start_ms
    # usar un serial_number arbitrario
    m.serial_number = 0x12345678
    # añadir al builder:
    builder.add(m)

    # Event START (requerido para actividad). Marca el arranque del cronómetro
    # (TIMER START). Muchos softwares lo exigen para considerar la actividad
    # válida
    ev = EventMessage()
    ev.event = Event.TIMER
    ev.event_type = EventType.START
    ev.timestamp = start_ms
    builder.add(ev)

    # Records: Crea un RecordMessage por registro, asignando:
    total_dist = 0.0
    for r in recs:
        rm = RecordMessage()
        # tiempo de la muestra:
        rm.timestamp = datetime_to_ms(r["t"])
        # latitud/longitud en semicirculos:
        if r["lat"] is not None:
            rm.position_lat = deg_to_semicircles(r["lat"])
        if r["lon"] is not None:
            rm.position_long = deg_to_semicircles(r["lon"])
        # altitud en metros:
        if r["alt"] is not None:
            rm.altitude = r["alt"]
        # distancia en metros. Se guarda el último valor en total_dist para
        # asignarlo a lap/session:
        if r["dist"] is not None:
            rm.distance = r["dist"]
            total_dist = r["dist"]
        # velocidad en m/s:
        if r["spd"] is not None:
            rm.speed = r["spd"]
        # frecuencia cardíaca en bpm:
        if r["hr"] is not None:
            rm.heart_rate = int(round(r["hr"]))
        # cadencia en rpm:
        if r["cad"] is not None:
            rm.cadence = int(round(r["cad"]))
        # potencia en watts:
        if r["pw"] is not None:
            rm.power = int(round(r["pw"]))
        # temperatura en °C:
        if r["tmp"] is not None:
            rm.temperature = int(round(r["tmp"]))
        builder.add(rm)
    # Si no se ha medido distancia, total_dist queda a 0.0. Se puede
    # calcular a partir de velocidad y tiempo, dejarlo en 0.0, o calcularlo
    # por los valores del GPS

    # Event STOP (requerido): Marca el fin del cronómetro (TIMER STOP)
    ev2 = EventMessage()
    ev2.event = Event.TIMER
    ev2.event_type = EventType.STOP_ALL
    ev2.timestamp = end_ms
    builder.add(ev2)

    # Lap (requerido): Importante: el cálculo de elapsed divide por 1000
    # asumiendo que end_ms y start_ms están en ms. Asegúrate de que coincide
    # con la unidad devuelta por datetime_to_ms. Si en realidad son “segundos
    # FIT”, no dividas por 1000.
    lap = LapMessage()
    lap.start_time = start_ms
    lap.timestamp = end_ms
    # duración en segundos:
    elapsed = (end_ms - start_ms) / 1000.0
    # Si no hay pausas, elapsed == total_timer_time:
    lap.total_elapsed_time = elapsed
    lap.total_timer_time = elapsed
    # posiciones de inicio y fin si hay GPS:
    if recs[0].get("lat") is not None:
        lap.start_position_lat = deg_to_semicircles(recs[0]["lat"])
    if recs[0].get("lon") is not None:
        lap.start_position_long = deg_to_semicircles(recs[0]["lon"])
    if recs[-1].get("lat") is not None:
        lap.end_position_lat = deg_to_semicircles(recs[-1]["lat"])
    if recs[-1].get("lon") is not None:
        lap.end_position_long = deg_to_semicircles(recs[-1]["lon"])
    # ultimo valor de distancia acumulado en records:
    lap.total_distance = total_dist
    builder.add(lap)

    # Session: resumen la sesión completa (requerido)
    sess = SessionMessage()
    sess.start_time = start_ms
    sess.timestamp = end_ms
    sess.total_elapsed_time = elapsed
    sess.total_timer_time = elapsed
    sess.total_distance = total_dist
    # deporte principal. Necesario para que las apps lo clasifiquen bien:
    sess.sport = sport
    builder.add(sess)

    # Build: Nota: start_dt y end_dt son naive (sin tzinfo) y se les añade "Z".
    # Semánticamente “Z” significa UTC; si tu parse_timestamp ya convirtió a
    # UTC-naive, es correcto insistir en que representas UTC, pero si en el
    # futuro introduces tz-aware, mejor usa .astimezone(timezone.utc).
    # isoformat().replace('+00:00','Z')
    # Emitir el objeto Fit:
    fit_file = builder.build()
    return fit_file, {
        "points": len(recs),
        "start": start_dt.isoformat() + "Z",
        "end": end_dt.isoformat() + "Z",
        "distance_m": float(total_dist),
        "duration_s": float(elapsed),
    }


def main():
    # Parsear argumentos. Descripción en español:
    ap = argparse.ArgumentParser(description="Convierte CSV a FIT (actividad)")
    # argumentos:
    ap.add_argument("-i", "--input", required=True, help="Ruta al CSV")
    ap.add_argument("-o", "--output", required=True, help="Ruta de salida .fit")
    # Permite elegir deporte:
    ap.add_argument("--sport", choices=["cycling", "running", "other"], 
                    default="cycling", help="Deporte para la sesión FIT")
    # Permite asumir que distance está en km:
    ap.add_argument("--distance-km", action="store_true",
                    help="Si tu columna distance está en kilómetros (no metros)"
                    ", activa esta opción.")
    # Parsear la línea de comandos y guardar en args:
    args = ap.parse_args()

    # Mapear deporte. Se podría ampliar la lista:
    sport_map = {
        "cycling": Sport.CYCLING,
        "running": Sport.RUNNING,
        "other": Sport.GENERIC,
    }
    sport = sport_map[args.sport]

    # Lectura del CSV y construcción del FIT:
    header, rows = read_csv_loose(args.input)
    fit_file, info = build_fit_from_rows(header, rows, sport, 
                                         assume_distance_km=args.distance_km)
    # Escribir FIT:
    fit_file.to_file(args.output)

    # Mensajes de información para el usuario:
    # Ruta absoluta del archivo escrito:
    print(f"Escrito: {os.path.abspath(args.output)}")
    # Información de la sesión:
    print(f"Puntos: {info['points']}, Duración: {info['duration_s']:.1f} s, "
          f"Distancia: {info['distance_m']:.2f} m")
    # Tiempos de inicio y fin:
    print(f"Inicio: {info['start']}  Fin: {info['end']}")


if __name__ == "__main__":
    main()
