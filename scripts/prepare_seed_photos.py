"""Prepara fotografías de muestra desde el archivo original, sin modificarlo."""

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import sys
import unicodedata

from PIL import Image, ImageOps


GROUPS = {
    "casa-chapultepec-fotos": "CASA - Caborca , Chapultepec, Tijuana",
    "casa-las-palmas-fotos": "CASA - Calle Sacramento, Las Palmas, Tijuana",
    "casa-agua-caliente-fotos": "CASA - Residencial Agua Caliente, Parque Mariposa",
    "depa-playas-fotos": "DEPA - Costa by Frasa, Playas de Tijuana, Tijuana",
    "depa-rio-fotos": "DEPA - Frida Khalo 10606, Zona Urbana Río Tijuana, Tijuana",
    "depa-colinas-fotos": "DEPA - Bonaterra, Colinas de California, Tijuana",
}


def order(name):
    stem = unicodedata.normalize("NFKD", Path(name).stem).encode("ascii", "ignore").decode().lower()
    return (0 if stem.startswith("exterior") or stem == "depa" else 1, stem)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Uso: uv run python scripts/prepare_seed_photos.py ARCHIVO.zip")
    destination = Path(__file__).resolve().parents[1] / "backend" / "core" / "seed_photos"
    with ZipFile(sys.argv[1]) as archive:
        for key, group in GROUPS.items():
            entries = [item for item in archive.infolist() if f"/{group}/" in item.filename and Path(item.filename).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
            if not entries:
                raise SystemExit(f"No se encontraron fotos para {group}")
            folder = destination / key
            folder.mkdir(parents=True, exist_ok=True)
            for index, entry in enumerate(sorted(entries, key=lambda item: order(item.filename))[:5], 1):
                with Image.open(BytesIO(archive.read(entry))) as image:
                    image = ImageOps.exif_transpose(image).convert("RGB")
                    image.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
                    image.save(folder / f"{index:02}.webp", "WEBP", quality=78, method=6)
            print(f"{key}: {min(len(entries), 5)} fotos")


if __name__ == "__main__":
    main()
