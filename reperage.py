import struct
import zlib
from dataclasses import dataclass

from lecture import MAX_TEXTE, PdfInvalide, codes_qr, parcourir, rasteriser

MAX_FRAGMENTS = 1500
MAX_CODES = 32
AVIS_LIMITE = "Limite de lecture atteinte. Certaines zones ne sont pas affichées."


@dataclass(frozen=True)
class Bloc:
    gauche: int
    haut: int
    droite: int
    bas: int
    texte: str
    code: bool = False
    paiement: dict | None = None

    @property
    def milieu(self):
        return (self.haut + self.bas) / 2

    @property
    def hauteur(self):
        return self.bas - self.haut

    def zone(self, identifiant, largeur, hauteur):
        zone = {
            "id": identifiant,
            "type": "qr" if self.code else "texte",
            "texte": self.texte,
            "rect": [self.gauche / largeur, self.haut / hauteur,
                     (self.droite - self.gauche) / largeur, self.hauteur / hauteur],
        }
        if self.paiement:
            zone["paiement"] = self.paiement
        return zone


def cadrer(points, image):
    xs, ys = zip(*points)
    gauche, haut = max(0, min(xs)), max(0, min(ys))
    droite, bas = min(image.width, max(xs)), min(image.height, max(ys))
    if gauche < droite and haut < bas:
        return gauche, haut, droite, bas


def reperer_codes(image):
    codes = codes_qr(image)
    blocs = []
    for position, paiement in codes[:MAX_CODES]:
        coins = (position.top_left, position.top_right, position.bottom_left, position.bottom_right)
        limites = cadrer(((coin.x, coin.y) for coin in coins), image)
        if limites:
            blocs.append(Bloc(*limites, "QR-facture" if paiement else "Code QR", True, paiement))
    return blocs, len(codes) > MAX_CODES


def relever_fragments(page, image, restant):
    texte = page.get_textpage()
    try:
        if texte.count_chars() > MAX_TEXTE or restant <= 0:
            return [], True
        conversion = image.get_posconv(page)
        fragments = []
        nombre = texte.count_rects()
        for index in range(min(nombre, MAX_FRAGMENTS)):
            rectangle = texte.get_rect(index)
            x1, y1, x2, y2 = rectangle
            coins = (conversion.to_bitmap(x, y) for x in (x1, x2) for y in (y1, y2))
            limites = cadrer(coins, image)
            if not limites:
                continue
            valeur = " ".join(texte.get_text_bounded(*rectangle).split())
            if len(valeur) > restant:
                return fragments, True
            if valeur:
                fragments.append(Bloc(*limites, valeur))
                restant -= len(valeur)
        return fragments, nombre > MAX_FRAGMENTS
    finally:
        texte.close()


def meme_colonne(a, b, codes):
    centre_a = (a.gauche + a.droite) / 2
    centre_b = (b.gauche + b.droite) / 2
    for qr in codes:
        marge = qr.hauteur * 0.4
        if qr.haut - marge <= a.milieu <= qr.bas + marge:
            for limite in (qr.gauche, qr.droite):
                if centre_a < limite <= centre_b:
                    return False
    return True


def assembler(ligne, codes):
    courant = None
    for bloc in sorted(ligne, key=lambda b: b.gauche):
        if courant and meme_colonne(courant, bloc, codes):
            courant = Bloc(courant.gauche, min(courant.haut, bloc.haut),
                           max(courant.droite, bloc.droite), max(courant.bas, bloc.bas),
                           courant.texte + " " + bloc.texte)
        else:
            if courant:
                yield courant
            courant = bloc
    if courant:
        yield courant


def lignes(fragments, codes):
    ligne = []
    for bloc in sorted(fragments, key=lambda b: b.milieu):
        if ligne:
            repere = ligne[0]
            seuil = 0.45 * min(repere.hauteur, bloc.hauteur)
            if bloc.milieu - repere.milieu > seuil:
                yield from assembler(ligne, codes)
                ligne = []
        ligne.append(bloc)
    yield from assembler(ligne, codes)


def decrire(page, numero, restant):
    image = rasteriser(page)
    try:
        largeur, hauteur = image.width, image.height
        codes, trop_codes = reperer_codes(image)
        fragments, trop_texte = relever_fragments(page, image, restant)
    finally:
        image.close()
    avertissement = ""
    if trop_codes or trop_texte:
        avertissement = AVIS_LIMITE
    elif not fragments:
        avertissement = "Aucun texte exploitable sur cette page. Il peut s’agir d’un scan."
    blocs = sorted([*lignes(fragments, codes), *codes], key=lambda b: (b.haut, b.gauche))
    zones = [bloc.zone(f"p{numero}-z{i}", largeur, hauteur) for i, bloc in enumerate(blocs, 1)]
    return {"numero": numero, "largeur": largeur, "hauteur": hauteur,
            "avertissement": avertissement, "zones": zones}


def inventaire(pdf):
    pages = []
    restant = MAX_TEXTE
    for index in range(len(pdf)):
        page = pdf[index]
        try:
            description = decrire(page, index + 1, restant)
            pages.append(description)
            restant -= sum(len(z["texte"]) for z in description["zones"])
        finally:
            page.close()
    return pages


def inventorier(contenu: bytes) -> list[dict]:
    return parcourir(contenu, inventaire)


def paiement_unique(pages, strict=True):
    resultat = None
    for page in pages:
        for zone in page["zones"]:
            if qr := zone.get("paiement"):
                if resultat is not None and qr != resultat:
                    if strict:
                        raise PdfInvalide("Plusieurs QR-factures différents. Séparez les pièces.")
                    return None
                resultat = qr
    return resultat


def morceau(nom, donnees):
    somme = zlib.crc32(donnees, zlib.crc32(nom))
    return struct.pack(">I", len(donnees)) + nom + donnees + struct.pack(">I", somme)


def encoder_png(image):
    largeur, hauteur = image.width, image.height
    entete = struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0)
    pixels = memoryview(image.buffer).cast("B")
    compresseur = zlib.compressobj(level=3)
    donnees = bytearray()
    for y in range(hauteur):
        debut = y * image.stride
        ligne = pixels[debut:debut + 3 * largeur]
        donnees.extend(compresseur.compress(b"\0" + ligne))
    donnees.extend(compresseur.flush())
    return (b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", entete) + morceau(b"IDAT", donnees)
            + morceau(b"IEND", b""))


def rendre_page(contenu: bytes, numero: int) -> bytes:
    def rendu(pdf):
        if type(numero) is not int or not 1 <= numero <= len(pdf):
            raise PdfInvalide("Numéro de page invalide.")
        page = pdf[numero - 1]
        try:
            image = rasteriser(page, couleur=True)
            try:
                return encoder_png(image)
            finally:
                image.close()
        finally:
            page.close()

    return parcourir(contenu, rendu)
