import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import tkinter as tk
from tkinter import filedialog


# ============================================================
# CONFIGURACIÓN
# ============================================================

TARGET_SIZE_MB = 190
MAX_SIZE_MB = 200

SAFETY_FACTOR = 0.95

VIDEO_CODEC = "libx264"
ENCODER_PRESET = "medium"

# Modos disponibles
MODE_AUTO = "auto"
MODE_COPY = "copy"
MODE_ENCODE = "encode"


# ============================================================
# UTILIDADES
# ============================================================

def check_ffmpeg():

    if shutil.which("ffmpeg") is None:
        print("ERROR: FFmpeg no está disponible.")
        print("Ejecuta:")
        print("    ffmpeg -version")
        sys.exit(1)

    if shutil.which("ffprobe") is None:
        print("ERROR: FFprobe no está disponible.")
        sys.exit(1)


def format_time(seconds):

    seconds = int(seconds)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def get_file_size_mb(file_path):

    return file_path.stat().st_size / (
        1024 * 1024
    )


# ============================================================
# INFORMACIÓN DEL VIDEO
# ============================================================

def get_video_info(video_path):

    command = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if result.returncode != 0:

        print("ERROR leyendo el video.")
        print(result.stderr)

        sys.exit(1)

    data = json.loads(
        result.stdout
    )

    duration = float(
        data["format"]["duration"]
    )

    video_stream = next(
        (
            stream
            for stream in data["streams"]
            if stream["codec_type"] == "video"
        ),
        None,
    )

    audio_stream = next(
        (
            stream
            for stream in data["streams"]
            if stream["codec_type"] == "audio"
        ),
        None,
    )

    if video_stream is None:

        print(
            "ERROR: El archivo no contiene video."
        )

        sys.exit(1)

    # --------------------------------------------------------
    # Video bitrate
    # --------------------------------------------------------

    video_bitrate = video_stream.get(
        "bit_rate"
    )

    if video_bitrate:

        video_bitrate_kbps = (
            int(video_bitrate) / 1000
        )

    else:

        video_bitrate_kbps = None

    # --------------------------------------------------------
    # Audio bitrate
    # --------------------------------------------------------

    if audio_stream:

        audio_bitrate = audio_stream.get(
            "bit_rate"
        )

        if audio_bitrate:

            audio_bitrate_kbps = (
                int(audio_bitrate) / 1000
            )

        else:

            audio_bitrate_kbps = 64

    else:

        audio_bitrate_kbps = 0

    # --------------------------------------------------------
    # Total bitrate
    # --------------------------------------------------------

    total_bitrate = data["format"].get(
        "bit_rate"
    )

    if total_bitrate:

        total_bitrate_kbps = (
            int(total_bitrate) / 1000
        )

    else:

        total_bitrate_kbps = None

    return {
        "duration": duration,
        "width": video_stream.get("width"),
        "height": video_stream.get("height"),
        "video_bitrate_kbps": video_bitrate_kbps,
        "audio_bitrate_kbps": audio_bitrate_kbps,
        "total_bitrate_kbps": total_bitrate_kbps,
    }


# ============================================================
# SELECCIÓN DEL VIDEO
# ============================================================

def select_video():

    root = tk.Tk()
    root.withdraw()

    file_path = filedialog.askopenfilename(
        title="Selecciona el video",
        filetypes=[
            (
                "Videos",
                "*.mp4 *.mkv *.avi *.mov "
                "*.wmv *.flv *.webm *.m4v",
            ),
            (
                "Todos los archivos",
                "*.*",
            ),
        ],
    )

    root.destroy()

    if not file_path:

        print(
            "No seleccionaste ningún video."
        )

        sys.exit(0)

    return Path(file_path)


# ============================================================
# SELECCIÓN DEL MODO
# ============================================================

def select_mode():

    print()
    print("=" * 65)
    print("MODO DE PROCESAMIENTO")
    print("=" * 65)

    print()
    print("1 - Automático")
    print(
        "    Intenta dividir sin recodificar."
    )
    print(
        "    Si no cumple el tamaño, recodifica."
    )

    print()
    print("2 - Sin recodificar")
    print(
        "    Máxima velocidad y cero pérdida."
    )

    print()
    print("3 - Máxima compatibilidad")
    print(
        "    Recodifica directamente a H.264/AAC."
    )

    print()

    while True:

        option = input(
            "Selecciona una opción [1]: "
        ).strip()

        if option == "":
            return MODE_AUTO

        if option == "1":
            return MODE_AUTO

        if option == "2":
            return MODE_COPY

        if option == "3":
            return MODE_ENCODE

        print(
            "Opción inválida."
        )


# ============================================================
# CÁLCULO DE PARTES
# ============================================================

def calculate_parts(file_size_mb):

    return max(
        1,
        math.ceil(
            file_size_mb
            / TARGET_SIZE_MB
        ),
    )


# ============================================================
# CARPETA DE SALIDA
# ============================================================

def create_output_folder(video_path):

    output_folder = (
        video_path.parent
        / f"{video_path.stem}_parts"
    )

    output_folder.mkdir(
        exist_ok=True
    )

    return output_folder


# ============================================================
# DIVIDIR SIN RECODIFICAR
# ============================================================

def split_with_copy(
    video_path,
    output_folder,
    duration,
    parts,
):

    print()
    print("=" * 65)
    print("MODO SIN RECODIFICAR")
    print("=" * 65)

    print()
    print(
        "FFmpeg copiará directamente "
        "los streams originales."
    )

    print(
        "No habrá pérdida de calidad."
    )

    part_duration = (
        duration / parts
    )

    created_parts = []

    for part_number in range(
        1,
        parts + 1,
    ):

        start_time = (
            part_number - 1
        ) * part_duration

        if part_number == parts:

            current_duration = (
                duration
                - start_time
            )

        else:

            current_duration = (
                part_duration
            )

        output_path = (
            output_folder
            / (
                f"{video_path.stem}"
                f"_part_{part_number:02d}.mp4"
            )
        )

        print()
        print(
            f"Creando {output_path.name}"
        )

        command = [
            "ffmpeg",
            "-y",

            "-ss",
            str(start_time),

            "-i",
            str(video_path),

            "-t",
            str(current_duration),

            "-map",
            "0",

            "-c",
            "copy",

            "-avoid_negative_ts",
            "make_zero",

            str(output_path),
        ]

        result = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        if result.returncode != 0:

            print()
            print(
                "ERROR durante la división:"
            )

            print(
                result.stderr
            )

            return None

        size = get_file_size_mb(
            output_path
        )

        print(
            f"Tamaño: {size:.2f} MB"
        )

        created_parts.append(
            (
                output_path,
                size,
            )
        )

    return created_parts


# ============================================================
# CALCULAR BITRATE
# ============================================================

def calculate_video_bitrate(
    duration,
    audio_bitrate_kbps,
):

    target_bits = (
        TARGET_SIZE_MB
        * 1024
        * 1024
        * 8
    )

    total_bitrate_kbps = (
        target_bits
        / duration
        / 1000
    )

    video_bitrate = (
        total_bitrate_kbps
        - audio_bitrate_kbps
    )

    video_bitrate *= SAFETY_FACTOR

    return max(
        int(video_bitrate),
        50,
    )


# ============================================================
# CODIFICACIÓN DOS PASADAS
# ============================================================

def encode_two_pass(
    video_path,
    output_path,
    start_time,
    duration,
    video_bitrate,
    audio_bitrate,
):

    with tempfile.TemporaryDirectory() as temp_dir:

        pass_log = (
            Path(temp_dir)
            / "ffmpeg_pass"
        )

        print()
        print(
            f"Procesando: {output_path.name}"
        )

        print(
            f"Inicio:    "
            f"{format_time(start_time)}"
        )

        print(
            f"Duración:  "
            f"{format_time(duration)}"
        )

        print(
            f"Video:     "
            f"{video_bitrate} kbps"
        )

        print(
            f"Audio:     "
            f"{audio_bitrate:.0f} kbps"
        )

        # ----------------------------------------------------
        # PASS 1
        # ----------------------------------------------------

        command_pass1 = [
            "ffmpeg",
            "-y",

            "-ss",
            str(start_time),

            "-i",
            str(video_path),

            "-t",
            str(duration),

            "-map",
            "0:v:0",

            "-c:v",
            VIDEO_CODEC,

            "-preset",
            ENCODER_PRESET,

            "-b:v",
            f"{video_bitrate}k",

            "-pass",
            "1",

            "-passlogfile",
            str(pass_log),

            "-an",

            "-f",
            "null",

            "NUL",
        ]

        result = subprocess.run(
            command_pass1,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        if result.returncode != 0:

            print(
                "\nERROR durante PASS 1:"
            )

            print(
                result.stderr
            )

            return False

        # ----------------------------------------------------
        # PASS 2
        # ----------------------------------------------------

        command_pass2 = [
            "ffmpeg",
            "-y",

            "-ss",
            str(start_time),

            "-i",
            str(video_path),

            "-t",
            str(duration),

            "-map",
            "0:v:0",

            "-map",
            "0:a:0?",

            "-c:v",
            VIDEO_CODEC,

            "-preset",
            ENCODER_PRESET,

            "-b:v",
            f"{video_bitrate}k",

            "-pass",
            "2",

            "-passlogfile",
            str(pass_log),

            "-c:a",
            "aac",

            "-b:a",
            f"{int(audio_bitrate)}k",

            "-movflags",
            "+faststart",

            str(output_path),
        ]

        result = subprocess.run(
            command_pass2,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        if result.returncode != 0:

            print(
                "\nERROR durante PASS 2:"
            )

            print(
                result.stderr
            )

            return False

    return True


# ============================================================
# CODIFICACIÓN CON AJUSTE AUTOMÁTICO
# ============================================================

def encode_until_size_ok(
    video_path,
    output_path,
    start_time,
    duration,
    audio_bitrate,
):

    bitrate = calculate_video_bitrate(
        duration,
        audio_bitrate,
    )

    max_attempts = 5

    for attempt in range(
        1,
        max_attempts + 1,
    ):

        print()
        print(
            f"Intento {attempt}/{max_attempts}"
        )

        success = encode_two_pass(
            video_path,
            output_path,
            start_time,
            duration,
            bitrate,
            audio_bitrate,
        )

        if not success:
            return None

        size_mb = get_file_size_mb(
            output_path
        )

        print()
        print(
            f"Tamaño obtenido: "
            f"{size_mb:.2f} MB"
        )

        # ----------------------------------------------------
        # CORRECTO
        # ----------------------------------------------------

        if size_mb <= TARGET_SIZE_MB:

            print(
                f"✓ Correcto: "
                f"{size_mb:.2f} MB"
            )

            return size_mb

        # ----------------------------------------------------
        # DEMASIADO GRANDE
        # ----------------------------------------------------

        ratio = (
            TARGET_SIZE_MB
            / size_mb
        )

        bitrate = int(
            bitrate
            * ratio
            * 0.97
        )

        bitrate = max(
            bitrate,
            50,
        )

        print(
            f"Nuevo bitrate: "
            f"{bitrate} kbps"
        )

    final_size = get_file_size_mb(
        output_path
    )

    return final_size


# ============================================================
# CODIFICACIÓN COMPLETA
# ============================================================

def split_with_encoding(
    video_path,
    output_folder,
    duration,
    parts,
    audio_bitrate,
):

    print()
    print("=" * 65)
    print("MODO RECODIFICACIÓN")
    print("=" * 65)

    part_duration = (
        duration / parts
    )

    created_parts = []

    for part_number in range(
        1,
        parts + 1,
    ):

        start_time = (
            part_number - 1
        ) * part_duration

        if part_number == parts:

            current_duration = (
                duration
                - start_time
            )

        else:

            current_duration = (
                part_duration
            )

        output_path = (
            output_folder
            / (
                f"{video_path.stem}"
                f"_part_{part_number:02d}.mp4"
            )
        )

        size = encode_until_size_ok(
            video_path,
            output_path,
            start_time,
            current_duration,
            audio_bitrate,
        )

        if size is None:
            return None

        created_parts.append(
            (
                output_path,
                size,
            )
        )

    return created_parts


# ============================================================
# VERIFICACIÓN
# ============================================================

def verify_parts(
    parts,
    delete_oversized=False,
):

    print()
    print("=" * 65)
    print("VERIFICACIÓN FINAL")
    print("=" * 65)

    all_ok = True

    for part, size in parts:

        if size <= TARGET_SIZE_MB:

            status = "✓ OK"

        elif size <= MAX_SIZE_MB:

            status = "⚠ < 200 MB"

            all_ok = False

        else:

            status = "✗ EXCEDE 200 MB"

            all_ok = False

        print(
            f"{part.name:<45}"
            f"{size:>8.2f} MB   "
            f"{status}"
        )

        if (
            delete_oversized
            and size > MAX_SIZE_MB
        ):

            try:

                part.unlink()

                print(
                    f"Eliminado: "
                    f"{part.name}"
                )

            except OSError:
                pass

    return all_ok


# ============================================================
# PROCESAMIENTO PRINCIPAL
# ============================================================

def split_video(
    video_path,
    mode,
):

    print()
    print("=" * 65)
    print("VIDEO SPLITTER v4")
    print("=" * 65)

    print()
    print(
        "Analizando video..."
    )

    info = get_video_info(
        video_path
    )

    duration = info["duration"]

    original_size = get_file_size_mb(
        video_path
    )

    print()
    print(
        f"Archivo:        "
        f"{video_path.name}"
    )

    print(
        f"Tamaño:         "
        f"{original_size:.2f} MB"
    )

    print(
        f"Duración:       "
        f"{format_time(duration)}"
    )

    print(
        f"Resolución:     "
        f"{info['width']}x"
        f"{info['height']}"
    )

    if info["total_bitrate_kbps"]:

        print(
            f"Bitrate total:  "
            f"{info['total_bitrate_kbps']:.0f} kbps"
        )

    if info["video_bitrate_kbps"]:

        print(
            f"Bitrate video:  "
            f"{info['video_bitrate_kbps']:.0f} kbps"
        )

    print(
        f"Bitrate audio:  "
        f"{info['audio_bitrate_kbps']:.0f} kbps"
    )

    print()
    print(
        f"Objetivo:       "
        f"{TARGET_SIZE_MB} MB"
    )

    print(
        f"Límite máximo:  "
        f"{MAX_SIZE_MB} MB"
    )

    # ========================================================
    # ¿NECESITA DIVIDIR?
    # ========================================================

    if original_size <= TARGET_SIZE_MB:

        print()
        print(
            f"El video ya está por debajo "
            f"de {TARGET_SIZE_MB} MB."
        )

        return

    # ========================================================
    # PARTES
    # ========================================================

    parts_count = calculate_parts(
        original_size
    )

    print()
    print(
        f"Se crearán "
        f"{parts_count} partes."
    )

    output_folder = (
        create_output_folder(
            video_path
        )
    )

    print()
    print(
        "Salida:"
    )

    print(
        output_folder
    )

    # ========================================================
    # AUTOMÁTICO
    # ========================================================

    if mode in (
        MODE_AUTO,
        MODE_COPY,
    ):

        copy_parts = split_with_copy(
            video_path,
            output_folder,
            duration,
            parts_count,
        )

        if copy_parts is not None:

            copy_ok = all(
                size <= TARGET_SIZE_MB
                for _, size
                in copy_parts
            )

            if copy_ok:

                print()
                print(
                    "✓ La división sin "
                    "recodificación fue suficiente."
                )

                verify_parts(
                    copy_parts
                )

                print()
                print(
                    "No fue necesario "
                    "recodificar el video."
                )

                print()
                print(
                    "Archivos guardados en:"
                )

                print(
                    output_folder
                )

                return

            if mode == MODE_COPY:

                print()
                print(
                    "⚠ El modo sin recodificar "
                    "no consiguió cumplir "
                    f"el objetivo de {TARGET_SIZE_MB} MB."
                )

                verify_parts(
                    copy_parts
                )

                return

            # ------------------------------------------------
            # AUTO -> pasar a recodificación
            # ------------------------------------------------

            print()
            print(
                "La división sin recodificar "
                "no cumple el tamaño objetivo."
            )

            print(
                "Cambiando automáticamente "
                "a recodificación..."
            )

            # Eliminar las partes anteriores
            for part, _ in copy_parts:

                try:
                    part.unlink()
                except OSError:
                    pass

    # ========================================================
    # RECODIFICACIÓN
    # ========================================================

    encoded_parts = split_with_encoding(
        video_path,
        output_folder,
        duration,
        parts_count,
        info["audio_bitrate_kbps"],
    )

    if encoded_parts is None:

        print()
        print(
            "ERROR: No fue posible "
            "crear las partes."
        )

        return

    # ========================================================
    # VERIFICACIÓN
    # ========================================================

    all_ok = verify_parts(
        encoded_parts
    )

    print()

    if all_ok:

        print(
            "✓ PROCESO TERMINADO "
            "CORRECTAMENTE."
        )

        print(
            f"Todas las partes están "
            f"por debajo de "
            f"{TARGET_SIZE_MB} MB."
        )

    else:

        print(
            "⚠ PROCESO TERMINADO "
            "CON ADVERTENCIAS."
        )

    print()
    print(
        "Archivos guardados en:"
    )

    print(
        output_folder
    )

    print()
    print("=" * 65)


# ============================================================
# MAIN
# ============================================================

def main():

    check_ffmpeg()

    video_path = select_video()

    mode = select_mode()

    split_video(
        video_path,
        mode,
    )


if __name__ == "__main__":
    main()