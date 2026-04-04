# Conversores de Archivos de Actividad Física (Spanish version. Below, english version)

Este proyecto contiene scripts para convertir archivos de actividad física entre **CSV** y **FIT**. Nace de la necesidad de modificar unos puntos específicos de potencia y no encontrar una herramienta que lo permita hacer. Es ideal para trabajar con datos de sensores o dispositivos de actividad física y transformarlos en formatos compatibles con plataformas de análisis.

## Scripts Incluidos

### 1. `fit_a_csv.py`
Convierte un archivo **FIT** (Flexible and Interoperable Data Transfer) en uno o varios archivos **CSV**.

#### Características:
* Extrae todos los mensajes y campos de un archivo FIT.
* Genera un archivo CSV por tipo de mensaje (`record`, `lap`, `event`, `session`, etc.).
* Opcionalmente, genera un único archivo CSV con todos los mensajes.

#### Uso:
```bash
python fit_a_csv.py-i <ruta_al_fit> -o <directorio_de_salida>
```
### 2. `csv_a_fit.py`
Convierte un archivo **CSV** en un archivo **FIT**.

#### Características:
- Soporta CSV con separadores `;` o `,`.
- Mapeo flexible de columnas como `timestamp`, `position_lat`, `position_long`, `altitude`, `distance`, `speed`, `heart_rate`, `cadence`, `power`, y `temperature`.
- Conversión automática de unidades:
  - `timestamp`: milisegundos desde UNIX epoch.
  - `position_lat`/`position_long`: de grados decimales a semicircles.
  - `distance`: de kilómetros a metros (opcional).
  - `speed`: de km/h a m/s (si es necesario).
- Genera mensajes FIT como:
  - `FileId` (actividad)
  - `Event` (inicio y fin)
  - `Records`
  - `Lap`
  - `Session`

#### Uso:
```bash
python csv_a_fit.py -i <ruta_al_csv> -o <ruta_de_salida_fit>
```

#### Argumentos:
*   `-i`, `--input`: Ruta al archivo CSV de entrada (obligatorio).
*   `-o`, `--output`: Ruta al archivo FIT de salida (obligatorio).
*   `--sport`: Deporte para la sesión FIT. Opciones: `cycling` (por defecto), `running`, `other`.
*   `--distance-km`: Indica que la columna `distance` está en kilómetros (se convierte automáticamente a metros).

##### Ejemplo:

```bash
python csv_a_fit.py-i entrada.csv -o salida.fit --sport cycling --distance-km
```

#### Argumentos:
*   `-i`, `--input`: Ruta al archivo FIT de entrada (obligatorio).
*   `-o`, `--outdir`: Directorio de salida para los archivos CSV (por defecto: `fit_csv_export`).
*   `--one-file`: Genera un único archivo CSV con todos los mensajes (`all_messages.csv`).

#### Ejemplo:
```bash
python fit_a_csv.py -i entrada.fit -o salida_csv --one-file
```

## Requisitos

*   Python 3.7 o superior.
*   Librerías necesarias:
    *   `fitdecode` (para leer archivos FIT)
    *   `fit_tool` (para generar archivos FIT)
    *   `xml.etree.ElementTree` (incluida en la biblioteca estándar de Python)

Instala las dependencias con:

```bash
pip install fitdecode
pip install fit_tool
```

### Interfaz grafica (nuevo)

Tambien puedes usar una interfaz web local para hacer todo el flujo sin comandos manuales:

1. FIT -> CSV
2. Edicion visual del CSV (por ejemplo `record.csv`)
3. CSV -> FIT

#### Instalacion y uso

```bash
pip install -r requirements.txt
streamlit run interfaz_fit.py
```

Al ejecutar, Streamlit te mostrara una URL local en el navegador.

## Estructura del Proyecto
```bash
.
├── [csv_a_fit.py] # Script para convertir CSV a FIT
├── [fit_a_csv.py] # Script para convertir FIT a CSV
├── entrada/       # Carpeta sugerida para archivos de entrada
├── salida_csv/    # Carpeta sugerida para archivos CSV de salida
├── salida_fit/    # Carpeta sugerida para archivos FIT de salida
```

## Licencia

Este proyecto está bajo la licencia `MIT`


---------------------------------------------------------------------------------------------------------------------------------

# Fitness Activity File Converters

This project contains scripts to convert fitness activity files between **CSV** and **FIT**. It was born out of the need to modify specific power data points and not finding a tool that allowed it. It’s ideal for working with sensor or fitness device data and transforming them into formats compatible with analysis platforms.

## Included Scripts

### 1. `fit_a_csv.py`
Converts a **FIT** (Flexible and Interoperable Data Transfer) file into one or multiple **CSV** files.

#### Features:
* Extracts all messages and fields from a FIT file..
* Generates one CSV per message type(`record`, `lap`, `event`, `session`, etc.).
* Optionally generates a single CSV containing all messages.

#### Usage:
```bash
python fit_a_csv.py-i <ruta_al_fit> -o <directorio_de_salida>
```
### 2. `csv_a_fit.py`
Converts a **CSV** file into a **FIT** file.

#### Features:
- Supports CSV with `;` o `,` separators.
- Flexible mapping for columns such as `timestamp`, `position_lat`, `position_long`, `altitude`, `distance`, `speed`, `heart_rate`, `cadence`, `power`, and `temperature`.
- Automatic unit conversions:
  - `timestamp`: milliseconds since UNIX epoch.
  - `position_lat`/`position_long`: decimal degrees to semicircles.
  - `distance`: kilometers to meters (optional).
  - `speed`: km/h to m/s (if needed).
- Generates FIT messages:
  - `FileId` (activity)
  - `Event` (start and end)
  - `Records`
  - `Lap`
  - `Session`

#### Usage:
```bash
python csv_a_fit.py -i <ruta_al_csv> -o <ruta_de_salida_fit>
```

#### Arguments:
*   `-i`, `--input`: Path to the input CSV file (required)
*   `-o`, `--output`: Path to the output FIT file (required).
*   `--sport`: Sport type for the FIT session. Options:  `cycling` (by default), `running`, `other`.
*   `--distance-km`: Indicates that the `distance` column is in kilometers (automatically converted to meters)

##### Example:

```bash
python csv_a_fit.py-i entrada.csv -o salida.fit --sport cycling --distance-km
```

#### Arguments:
*   `-i`, `--input`: Path to the input FIT file (required)
*   `-o`, `--outdir`: Output directory for CSV files (default: `fit_csv_export`)
*   `--one-file`: Generates a single CSV containing all messages (`all_messages.csv`).

#### Example:
```bash
python fit_a_csv.py -i entrada.fit -o salida_csv --one-file
```

## Requirements:

*   Python 3.7 or higher.
*   Required libraries:
    *   `fitdecode` (to read FIT files)
    *   `fit_tool` (to generate FIT files)
    *   `xml.etree.ElementTree` (included in Python’s standard library)

Install dependencies with:

```bash
pip install fitdecode
pip install fit_tool
```

### Graphical interface (new)

You can also use a local web interface to run the full workflow without manual command editing:

1. FIT -> CSV
2. Visual CSV editing (for example `record.csv`)
3. CSV -> FIT

#### Install and run

```bash
pip install -r requirements.txt
streamlit run interfaz_fit.py
```

When running, Streamlit shows a local URL in your browser.

## Project Structure
```bash
.
├── [csv_a_fit.py] # Script to convert CSV to FIT
├── [fit_a_csv.py] # Script to convert FIT to CSV
├── entrada/       # Suggested folder for input files
├── salida_csv/    # Suggested folder for CSV output
├── salida_fit/    # Suggested folder for FIT output
```

## License

This project is licensed under the `MIT` License