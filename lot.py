from base64 import b64encode
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as ErreurZip

from lecture import MAX_OCTETS, PdfInvalide


MAX_DOCUMENTS = 200
MAX_LOT = 24 * 1024 * 1024


def ouvrir_lot(contenu):
    try:
        with ZipFile(BytesIO(contenu)) as archive:
            fichiers = []
            taille = 0
            for entree in archive.infolist():
                chemin = PurePosixPath(entree.filename.replace("\\", "/"))
                if entree.is_dir() or chemin.suffix.lower() != ".pdf" or "__MACOSX" in chemin.parts:
                    continue
                if (chemin.is_absolute() or ".." in chemin.parts or len(chemin.name) > 255
                        or entree.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or entree.flag_bits & 1):
                    raise PdfInvalide("Ce ZIP contient un PDF protégé ou non pris en charge.")
                taille += entree.file_size
                if len(fichiers) >= MAX_DOCUMENTS or taille > MAX_LOT or entree.file_size > MAX_OCTETS:
                    raise PdfInvalide("Limite de 200 PDF, 8 Mo par fichier et 24 Mo par lot.")
                with archive.open(entree) as source:
                    donnees = source.read(MAX_OCTETS + 1)
                if len(donnees) != entree.file_size or not donnees.startswith(b"%PDF-"):
                    raise PdfInvalide("Un PDF du ZIP est illisible. Importez les autres pièces séparément.")
                fichiers.append({"nom": chemin.name, "contenu": b64encode(donnees).decode("ascii")})
    except (BadZipFile, NotImplementedError, ErreurZip, EOFError, UnicodeError, OSError):
        raise PdfInvalide("Archive ZIP illisible. Importez les PDF séparément.") from None
    if not fichiers:
        raise PdfInvalide("Aucun PDF dans cette archive.")
    return {"fichiers": sorted(fichiers, key=lambda fichier: fichier["nom"])}
