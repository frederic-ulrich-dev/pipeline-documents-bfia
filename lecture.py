from dataclasses import dataclass, field
from math import isfinite
from threading import Lock

import pypdfium2 as pdfium
import zxingcpp

MAX_OCTETS = 8 * 1024 * 1024
MAX_PAGES = 10
MAX_TEXTE = 80000
ACCES_PDF = Lock()


class PdfInvalide(ValueError):
    pass


@dataclass(frozen=True)
class Document:
    nom: str
    pdf: bytes = field(repr=False)
    texte: str = field(repr=False)

    @classmethod
    def ouvrir(cls, nom, contenu):
        if not isinstance(nom, str) or not nom.lower().endswith(".pdf") or len(nom) > 255:
            raise PdfInvalide("Sélectionnez un fichier PDF.")
        return cls(nom, contenu, lire_texte(contenu))


def parcourir(contenu, traitement):
    if not isinstance(contenu, bytes) or not contenu.startswith(b"%PDF-") or len(contenu) > MAX_OCTETS:
        raise PdfInvalide("PDF non reconnu ou supérieur à 8 Mo.")
    try:
        with ACCES_PDF, pdfium.PdfDocument(contenu) as pdf:
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise PdfInvalide(f"Le PDF doit comporter entre 1 et {MAX_PAGES} pages.")
            return traitement(pdf)
    except (pdfium.PdfiumError, RuntimeError, OverflowError) as erreur:
        raise PdfInvalide("PDF illisible ou protégé. Vérifiez le fichier.") from erreur


def extraire_texte(pdf):
    pages = []
    longueur = 0
    for i in range(len(pdf)):
        page = pdf[i]
        try:
            texte = page.get_textpage()
            longueur += texte.count_chars()
            if longueur > MAX_TEXTE:
                raise PdfInvalide("Texte trop long pour le tri. Séparez le document.")
            pages.append(texte.get_text_bounded().strip())
        finally:
            page.close()
    return "\n".join(pages).strip()


def lire_texte(contenu):
    return parcourir(contenu, extraire_texte)


def paiement(message):
    lignes = message.splitlines()
    if len(lignes) < 31 or lignes[:3] != ["SPC", "0200", "1"] or lignes[30] != "EPD":
        return None
    return {
        "iban": lignes[3].strip() or None,
        "montant": lignes[18].strip() or None,
        "devise": lignes[19].strip() or None,
        "reference": lignes[28].strip() or None,
    }


def rasteriser(page, couleur=False):
    largeur, hauteur = page.get_size()
    if not all(isfinite(n) and n > 0 for n in (largeur, hauteur)):
        raise PdfInvalide("Dimensions de page invalides.")
    echelle = min(2.5, 2600 / max(largeur, hauteur))
    return page.render(scale=echelle, grayscale=not couleur, rev_byteorder=couleur,
                       limit_image_cache=True)


def codes_qr(image):
    pixels = memoryview(image.buffer).cast("B", shape=(image.height, image.stride))
    codes = zxingcpp.read_barcodes(pixels, formats=zxingcpp.BarcodeFormat.QRCode,
                                    text_mode=zxingcpp.TextMode.Plain)
    return [(code.position, paiement(code.text)) for code in codes]


def decoder_page(page):
    image = rasteriser(page)
    try:
        return [qr for _, qr in codes_qr(image) if qr]
    finally:
        image.close()


def extraire_paiement(pdf):
    resultat = None
    for i in reversed(range(len(pdf))):
        page = pdf[i]
        try:
            for qr in decoder_page(page):
                if resultat is not None and qr != resultat:
                    raise PdfInvalide("Plusieurs QR-factures différents. Séparez les pièces.")
                resultat = qr
        finally:
            page.close()
    return resultat


def lire_qr(contenu):
    return parcourir(contenu, extraire_paiement)
