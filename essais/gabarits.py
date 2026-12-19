"""Cinq mises en page de pièces commerciales, dessinées avec reportlab."""

import io

from reportlab import rl_config
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from qrfacture import dessiner_bulletin

rl_config.invariant = 1

LARGEUR, HAUTEUR = A4
MENTION = "Document fictif – banc d'essai"
GABARITS = {
    "A": {"police": "Helvetica", "gras": "Helvetica-Bold", "accent": (0.12, 0.32, 0.55),
          "entete": "gauche", "tableau": "grille", "totaux": "droite", "corps": 9.5, "gauche": 20},
    "B": {"police": "Helvetica", "gras": "Helvetica-Bold", "accent": (0.58, 0.16, 0.20),
          "entete": "bandeau", "tableau": "zebre", "totaux": "encadre", "corps": 9, "gauche": 20},
    "C": {"police": "Times-Roman", "gras": "Times-Bold", "accent": (0.25, 0.25, 0.25),
          "entete": "centre", "tableau": "filets", "totaux": "droite", "corps": 10.5, "gauche": 22},
    "D": {"police": "Helvetica", "gras": "Helvetica-Bold", "accent": (0.10, 0.45, 0.36),
          "entete": "colonne", "tableau": "simple", "totaux": "gauche", "corps": 9, "gauche": 26},
    "E": {"police": "Courier", "gras": "Courier-Bold", "accent": (0, 0, 0),
          "entete": "droite", "tableau": "tirets", "totaux": "points", "corps": 9, "gauche": 18},
}
DROITE = 190 * mm
BAS = 24 * mm
BAS_BULLETIN = 114 * mm


class Rendu:
    def __init__(self, piece, total=None):
        self.piece = piece
        self.s = GABARITS[piece["gabarit"]]
        self.gauche = self.s["gauche"] * mm
        self.total = total
        self.sortie = io.BytesIO()
        self.c = canvas.Canvas(self.sortie, pagesize=A4, invariant=1, pageCompression=1)
        self.c.setTitle(piece["titre_pdf"])
        self.c.setSubject(MENTION)
        self.c.setKeywords(MENTION)
        self.c.setAuthor("Banc d'essai")
        self.c.setCreator("essais/generer_lot.py")
        self.page = 1
        self.y = HAUTEUR

    # ------------------------------------------------------------ outils

    def police(self, gras=False, taille=None):
        self.c.setFont(self.s["gras"] if gras else self.s["police"], taille or self.s["corps"])

    def accent(self, fond=False):
        r, v, b = self.s["accent"]
        (self.c.setFillColorRGB if fond else self.c.setStrokeColorRGB)(r, v, b)

    def noir(self):
        self.c.setFillGray(0)
        self.c.setStrokeGray(0)

    def interligne(self, taille=None):
        return (taille or self.s["corps"]) * 1.35

    def place(self, hauteur, limite=BAS):
        if self.y - hauteur < limite:
            self.nouvelle_page()

    def nouvelle_page(self):
        self.pied()
        self.c.showPage()
        self.page += 1
        self.suite()

    def numero_page(self):
        if self.total and self.total > 1:
            self.c.setFont("Helvetica", 7.5)
            self.c.setFillGray(0.35)
            mots = {"fr": "Page", "de": "Seite", "it": "Pagina"}[self.piece["langue"]]
            self.c.drawRightString(DROITE, HAUTEUR - 10 * mm, f"{mots} {self.page}/{self.total}")
            self.noir()

    def pied(self):
        if self.bulletin_ici:
            return
        e = self.piece["emetteur"]
        morceaux = [e["nom"], f"{e['rue']} {e['numero']}", f"{e['npa']} {e['ville']}"]
        morceaux += [x for x in (e.get("tel"), e.get("ide")) if x]
        self.c.setFont("Helvetica", 7)
        self.c.setFillGray(0.4)
        texte = " · ".join(morceaux)
        if self.s["entete"] == "droite":
            self.c.drawString(self.gauche, 12 * mm, texte)
        else:
            self.c.drawCentredString((self.gauche + DROITE) / 2, 12 * mm, texte)
        self.noir()

    # ------------------------------------------------------------ en-tête

    def adresse(self, x, y, lignes, taille=None, gras_premiere=True):
        for i, ligne in enumerate(lignes):
            self.police(gras_premiere and i == 0, taille)
            self.c.drawString(x, y, ligne)
            y -= self.interligne(taille)
        return y

    def lignes_emetteur(self):
        e = self.piece["emetteur"]
        return [f"{e['rue']} {e['numero']}", f"{e['npa']} {e['ville']}"] + [x for x in (e.get("tel"),) if x]

    def entete(self):
        e, d = self.piece["emetteur"], self.piece["destinataire"]
        dest = [d["nom"]] + d.get("attention", []) + [f"{d['rue']} {d['numero']}", f"{d['npa']} {d['ville']}"]
        forme = self.s["entete"]
        c = self.c
        if forme == "gauche":
            self.accent(True)
            self.police(True, 16)
            c.drawString(self.gauche, 274 * mm, e["nom"])
            self.noir()
            self.adresse(self.gauche, 268 * mm, self.lignes_emetteur(), 8.5, False)
            fin = self.adresse(118 * mm, 248 * mm, dest)
        elif forme == "bandeau":
            self.accent(True)
            c.rect(0, 262 * mm, LARGEUR, 35 * mm, stroke=0, fill=1)
            c.setFillGray(1)
            self.police(True, 17)
            c.drawString(self.gauche, 282 * mm, e["nom"])
            self.police(False, 8.5)
            c.drawString(self.gauche, 274 * mm, " · ".join(self.lignes_emetteur()))
            if e.get("ide"):
                c.drawRightString(DROITE, 282 * mm, e["ide"])
            self.noir()
            fin = self.adresse(self.gauche, 246 * mm, dest)
            if self.piece.get("meta"):
                self.meta_colonne(120 * mm, 246 * mm, self.piece["meta"])
        elif forme == "centre":
            self.police(True, 18)
            c.drawCentredString(LARGEUR / 2, 278 * mm, e["nom"])
            self.police(False, 9)
            c.drawCentredString(LARGEUR / 2, 272 * mm, " – ".join(self.lignes_emetteur()))
            c.setLineWidth(0.6)
            c.line(self.gauche, 268 * mm, DROITE, 268 * mm)
            fin = self.adresse(118 * mm, 250 * mm, dest)
        elif forme == "colonne":
            self.accent(True)
            c.rect(0, 0, 12 * mm, HAUTEUR, stroke=0, fill=1)
            self.police(True, 15)
            c.drawRightString(DROITE, 278 * mm, e["nom"])
            self.noir()
            self.police(False, 8.5)
            y = 272 * mm
            for ligne in self.lignes_emetteur() + ([e["ide"]] if e.get("ide") else []):
                c.drawRightString(DROITE, y, ligne)
                y -= 11
            fin = self.adresse(self.gauche, 244 * mm, dest)
            if self.piece.get("meta"):
                self.meta_cadre(122 * mm, 244 * mm, self.piece["meta"])
        else:
            self.adresse(128 * mm, 280 * mm, [e["nom"]] + self.lignes_emetteur(), 9)
            fin = self.adresse(self.gauche, 250 * mm, dest, 9)
        self.y = min(fin, 226 * mm) - 6 * mm

    def meta_colonne(self, x, y, meta):
        for etiquette, valeur in meta:
            self.police(False, 8)
            self.c.setFillGray(0.35)
            self.c.drawString(x, y, etiquette)
            self.noir()
            self.police(True, 9)
            self.c.drawString(x + 32 * mm, y, valeur)
            y -= 12

    def meta_cadre(self, x, y, meta):
        hauteur = len(meta) * 12 + 8
        self.accent()
        self.c.setLineWidth(0.8)
        self.c.rect(x - 3 * mm, y - hauteur + 9, DROITE - x + 3 * mm, hauteur, stroke=1, fill=0)
        self.noir()
        for etiquette, valeur in meta:
            self.police(False, 8.5)
            self.c.drawString(x, y, etiquette)
            self.police(True, 8.5)
            self.c.drawRightString(DROITE - 3 * mm, y, valeur)
            y -= 12

    def titre(self):
        texte = self.piece.get("titre")
        if self.piece.get("lieu_date"):
            self.police(False)
            if self.s["entete"] in ("gauche", "centre"):
                self.c.drawRightString(DROITE, self.y, self.piece["lieu_date"])
            else:
                self.c.drawString(self.gauche, self.y, self.piece["lieu_date"])
            self.y -= 10 * mm
        if not texte:
            return
        forme = self.s["entete"]
        c = self.c
        if forme == "gauche":
            self.accent(True)
            self.police(True, 15)
            c.drawString(self.gauche, self.y, texte)
        elif forme == "bandeau":
            self.accent(True)
            self.police(True, 14)
            c.drawString(self.gauche, self.y, texte.upper())
        elif forme == "centre":
            self.police(True, 16)
            c.drawCentredString((self.gauche + DROITE) / 2, self.y, texte)
        elif forme == "colonne":
            self.police(True, 15)
            c.drawString(self.gauche, self.y, texte)
            self.accent(True)
            c.rect(self.gauche, self.y - 3 * mm, 30 * mm, 1.2 * mm, stroke=0, fill=1)
        else:
            self.police(True, 12)
            c.drawString(self.gauche, self.y, texte)
            self.police(False, 9)
            c.drawString(self.gauche, self.y - 10, "=" * min(60, len(texte) + 8))
        self.noir()
        self.y -= 11 * mm
        if self.piece.get("meta") and forme not in ("bandeau", "colonne"):
            self.meta_flux(self.piece["meta"])

    def meta_flux(self, meta):
        forme = self.s["entete"]
        if forme == "centre":
            self.police(False)
            texte = "   ·   ".join(f"{e} : {v}" if self.piece["langue"] == "fr" else f"{e}: {v}" for e, v in meta)
            for ligne in simpleSplit(texte, self.s["police"], self.s["corps"], DROITE - self.gauche):
                self.c.drawString(self.gauche, self.y, ligne)
                self.y -= self.interligne()
        else:
            largeur = max(self.c.stringWidth(e + " ", self.s["police"], self.s["corps"]) for e, _ in meta)
            for etiquette, valeur in meta:
                self.police(False)
                if forme == "droite":
                    self.c.drawString(self.gauche, self.y, etiquette.ljust(18, ".") + ": " + valeur)
                else:
                    self.c.drawString(self.gauche, self.y, etiquette)
                    self.police(True)
                    self.c.drawString(self.gauche + largeur + 4 * mm, self.y, valeur)
                self.y -= self.interligne()
        self.y -= 4 * mm

    def suite(self):
        """En-tête réduit des pages suivantes."""
        self.numero_page()
        self.police(True, 9)
        self.c.drawString(self.gauche, HAUTEUR - 14 * mm, self.piece["emetteur"]["nom"])
        if self.piece.get("rappel_page"):
            self.police(False, 9)
            self.c.drawString(self.gauche, HAUTEUR - 19 * mm, self.piece["rappel_page"])
        if self.s["entete"] == "colonne":
            self.accent(True)
            self.c.rect(0, 0, 12 * mm, HAUTEUR, stroke=0, fill=1)
            self.noir()
        self.y = HAUTEUR - 30 * mm

    # ------------------------------------------------------------ blocs

    def texte(self, contenu, gras=False, taille=None):
        taille = taille or self.s["corps"]
        lignes = simpleSplit(contenu, self.s["gras"] if gras else self.s["police"], taille, DROITE - self.gauche)
        for ligne in lignes:
            self.place(self.interligne(taille))
            self.police(gras, taille)
            self.c.drawString(self.gauche, self.y, ligne)
            self.y -= self.interligne(taille)
        self.y -= taille * 0.6

    def intertitre(self, contenu):
        self.place(30)
        self.y -= 2
        if self.s["entete"] in ("gauche", "bandeau", "colonne"):
            self.accent(True)
        self.texte(contenu, True, self.s["corps"] + 1.5)
        self.noir()

    def largeurs(self, colonnes):
        utile = DROITE - self.gauche
        fixe = sum(c[1] for c in colonnes if c[1]) * mm
        return [c[1] * mm if c[1] else utile - fixe for c in colonnes]

    def tableau(self, colonnes, lignes):
        largeurs = self.largeurs(colonnes)
        self.entete_tableau(colonnes, largeurs)
        for n, ligne in enumerate(lignes):
            morceaux = [simpleSplit(v, self.s["police"], self.s["corps"], l - 3 * mm) or [""]
                        for v, l in zip(ligne, largeurs)]
            hauteur = max(len(m) for m in morceaux) * self.interligne() + 4
            if self.y - hauteur < BAS:
                self.nouvelle_page()
                self.entete_tableau(colonnes, largeurs)
            self.rangee(colonnes, largeurs, morceaux, hauteur, n)
        self.y -= 3 * mm

    def entete_tableau(self, colonnes, largeurs):
        forme = self.s["tableau"]
        hauteur = self.interligne() + 5
        self.place(hauteur * 3)
        c = self.c
        if forme in ("grille", "zebre"):
            r, v, b = self.s["accent"]
            if forme == "grille":
                c.setFillColorRGB(0.85 + r * 0.15, 0.85 + v * 0.15, 0.85 + b * 0.15)
            else:
                c.setFillColorRGB(r, v, b)
            c.rect(self.gauche, self.y - hauteur + self.interligne() - 1, DROITE - self.gauche, hauteur,
                   stroke=0, fill=1)
            c.setFillGray(1 if forme == "zebre" else 0)
        x = self.gauche
        self.police(True)
        for (titre, _, align), largeur in zip(colonnes, largeurs):
            self.cellule(titre, x, largeur, align)
            x += largeur
        self.noir()
        c.setLineWidth(0.6)
        if forme in ("filets", "simple"):
            c.line(self.gauche, self.y - 4, DROITE, self.y - 4)
            if forme == "filets":
                c.line(self.gauche, self.y + self.interligne(), DROITE, self.y + self.interligne())
        if forme == "tirets":
            self.police(False)
            tiret = c.stringWidth("-", "Courier", self.s["corps"])
            c.drawString(self.gauche, self.y - 9, "-" * int((DROITE - self.gauche) / tiret))
            self.y -= 4
        self.y -= hauteur

    def cellule(self, valeur, x, largeur, align, y=None):
        y = self.y if y is None else y
        if align == "d":
            self.c.drawRightString(x + largeur - 1.5 * mm, y, valeur)
        elif align == "c":
            self.c.drawCentredString(x + largeur / 2, y, valeur)
        else:
            self.c.drawString(x + 1.5 * mm, y, valeur)

    def rangee(self, colonnes, largeurs, morceaux, hauteur, n):
        forme = self.s["tableau"]
        c = self.c
        haut = self.y + self.interligne() - 2
        if forme == "zebre" and n % 2:
            c.setFillGray(0.93)
            c.rect(self.gauche, haut - hauteur, DROITE - self.gauche, hauteur, stroke=0, fill=1)
            self.noir()
        x = self.gauche
        self.police(False)
        for (_, _, align), largeur, lignes in zip(colonnes, largeurs, morceaux):
            y = self.y
            for ligne in lignes:
                self.cellule(ligne, x, largeur, align, y)
                y -= self.interligne()
            x += largeur
        if forme == "grille":
            c.setLineWidth(0.4)
            c.setStrokeGray(0.55)
            c.rect(self.gauche, haut - hauteur, DROITE - self.gauche, hauteur, stroke=1, fill=0)
            x = self.gauche
            for largeur in largeurs[:-1]:
                x += largeur
                c.line(x, haut - hauteur, x, haut)
            self.noir()
        elif forme == "filets":
            c.setLineWidth(0.3)
            c.setStrokeGray(0.7)
            c.line(self.gauche, haut - hauteur, DROITE, haut - hauteur)
            self.noir()
        self.y -= hauteur

    def totaux(self, lignes):
        forme = self.s["totaux"]
        pas = self.interligne() + 3
        self.place(pas * len(lignes) + 12)
        c = self.c
        if forme == "points":
            for etiquette, valeur, gras in lignes:
                self.police(gras)
                largeur = c.stringWidth(valeur, self.s["police"], self.s["corps"])
                place = (DROITE - self.gauche - largeur
                         - c.stringWidth(etiquette + "  ", self.s["police"], self.s["corps"]))
                points = "." * max(2, int(place / c.stringWidth(".", self.s["police"], self.s["corps"])))
                c.drawString(self.gauche, self.y, f"{etiquette} {points}")
                c.drawRightString(DROITE, self.y, valeur)
                self.y -= pas
            self.y -= 4 * mm
            return
        x_etiquette, x_valeur = {"droite": (112 * mm, DROITE), "encadre": (116 * mm, DROITE - 3 * mm),
                                 "gauche": (self.gauche, self.gauche + 85 * mm)}[forme]
        haut = self.y + self.interligne()
        for i, (etiquette, valeur, gras) in enumerate(lignes):
            if gras and forme in ("droite", "gauche"):
                c.setLineWidth(0.8)
                c.line(x_etiquette, self.y + self.interligne() - 1, x_valeur, self.y + self.interligne() - 1)
            self.police(gras)
            c.drawString(x_etiquette, self.y, etiquette)
            c.drawRightString(x_valeur, self.y, valeur)
            self.y -= pas
        if forme == "encadre":
            self.accent()
            c.setLineWidth(1.2)
            c.rect(x_etiquette - 3 * mm, self.y + pas - 5, DROITE - x_etiquette + 3 * mm, haut - self.y - pas + 7,
                   stroke=1, fill=0)
            self.noir()
        self.y -= 5 * mm

    def signature(self, lignes):
        self.place(len(lignes) * self.interligne() + 14 * mm)
        self.y -= 4 * mm
        for i, ligne in enumerate(lignes):
            self.police(i == len(lignes) - 1 and len(lignes) > 1)
            self.c.drawString(self.gauche if self.s["entete"] != "gauche" else 118 * mm, self.y, ligne)
            self.y -= self.interligne() + (8 * mm if i == len(lignes) - 2 else 0)
        self.y -= 4 * mm

    # ------------------------------------------------------------ assemblage

    def produire(self):
        self.bulletin_ici = False
        self.numero_page()
        self.entete()
        self.titre()
        for bloc in self.piece["blocs"]:
            genre, *valeurs = bloc
            if genre == "saut":
                self.nouvelle_page()
            else:
                getattr(self, genre)(*valeurs)
        paiement = self.piece.get("paiement")
        if paiement:
            if self.piece.get("bulletin_seul") or self.y < BAS_BULLETIN:
                self.nouvelle_page()
            self.bulletin_ici = True
            dessiner_bulletin(self.c, paiement, self.piece["langue"])
        self.pied()
        self.c.showPage()
        self.c.save()
        return self.sortie.getvalue(), self.page


def rendre(piece):
    """Deux passages : le premier compte les pages pour numéroter « 1/2 »."""
    _, pages = Rendu(piece).produire()
    contenu, verifie = Rendu(piece, pages).produire()
    assert verifie == pages
    return contenu, pages
