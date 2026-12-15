import math
import random
import sys

import pygame
import pygame.gfxdraw as gfx

# =====================================================================
#   DRACHEN-SNAKE  –  Snake im dunklen Fantasy-Stil
# =====================================================================

# ---------- Einstellungen ----------
ZEILEN = 18                # Anzahl Felder von oben nach unten (Spalten passen sich an)
START_TEMPO = 7            # Schritte pro Sekunde am Anfang (kleiner = langsamer)
MAX_TEMPO = 14             # schneller wird es nie
PUNKTE_PRO_STUFE = 3       # alle 3 Äpfel wird die Schlange etwas schneller
SPAETE_KURVE = 0.18        # bis 18 % nach der Feldmitte zählt ein Tastendruck noch für diese Mitte
# Wie wahrscheinlich ein Apfel nahe am Rand erscheint (1.0 = normal):
# direkt am Rand, 1 Feld daneben, 2 Felder daneben
RAND_GEWICHTE = [0.12, 0.45, 0.8]

# Diese Werte werden beim Start passend zum Bildschirm berechnet
BREITE = HOEHE = ZELLE = SPALTEN = LEISTE = OX = OY = 0

# ---------- Fantasy-Farben (ruhig, kontrastreich, dunkel) ----------
BG_OBEN = (14, 18, 22)
BG_UNTEN = (8, 10, 13)

FELD_HELL = (34, 44, 38)
FELD_DUNKEL = (27, 36, 31)
FELD_KANTE = (44, 56, 48)

STEIN_HELL = (82, 86, 94)
STEIN = (54, 58, 66)
STEIN_DUNKEL = (24, 26, 32)
STEIN_FUGE = (18, 20, 24)

LEISTE_OBEN = (26, 28, 34)
LEISTE_UNTEN = (16, 18, 22)

KOPF_FARBE = (68, 134, 54)       # Drache: kräftiges Dunkelgrün am Kopf ...
SCHWANZ_FARBE = (26, 54, 34)     # ... bis tiefes Schwarzgrün am Schwanz
RUECKEN_LICHT = (128, 192, 96)
KONTUR = (10, 14, 11)
HORN = (224, 214, 182)           # Knochen-Hörner
HORN_SCHATTEN = (156, 144, 112)
HORN_DUNKEL = (52, 46, 34)
AUGE = (255, 194, 24)            # scharfes Reptilienauge

EISEN = (96, 102, 112)
EISEN_HELL = (154, 162, 174)
EISEN_DUNKEL = (22, 24, 28)
GOLD = (232, 182, 66)
GOLD_HELL = (252, 218, 120)

APFEL = (226, 48, 34)
APFEL_DUNKEL = (168, 26, 20)
APFEL_GLANZ = (255, 140, 116)
STIEL = (92, 54, 24)
BLATT = (76, 172, 56)

ZUNGE = (204, 26, 26)
WEISS = (246, 248, 250)
TEXT_GEDIMMT = (176, 182, 192)
SCHWARZ = (10, 12, 16)

OBEN, UNTEN, LINKS, RECHTS = (0, -1), (0, 1), (-1, 0), (1, 0)


# ---------- Größe an den Bildschirm anpassen ----------
def setze_groesse(breite, hoehe):
    global BREITE, HOEHE, ZELLE, SPALTEN, LEISTE, OX, OY
    BREITE, HOEHE = breite, hoehe
    LEISTE = hoehe // 11
    rand = hoehe // 26
    ZELLE = (hoehe - LEISTE - 2 * rand) // ZEILEN
    SPALTEN = (breite - 2 * rand) // ZELLE
    OX = (breite - SPALTEN * ZELLE) // 2                       # Spielfeld mittig
    OY = LEISTE + (hoehe - LEISTE - ZEILEN * ZELLE) // 2


def S(wert):
    """Rechnet eine Pixelgröße passend zur Feldgröße um (entworfen für 32 px)."""
    return wert * ZELLE / 32


# ---------- Hilfsfunktionen ----------
def kreis(flaeche, farbe, pos, r, glatt=True):
    """Kreis mit weichen Kanten (Anti-Aliasing)."""
    x, y, r = int(round(pos[0])), int(round(pos[1])), int(round(r))
    if r < 1:
        return
    gfx.filled_circle(flaeche, x, y, r, farbe)
    if glatt:
        gfx.aacircle(flaeche, x, y, r, farbe)


def vieleck(flaeche, farbe, punkte, kontur=None):
    punkte = [(int(round(x)), int(round(y))) for x, y in punkte]
    gfx.filled_polygon(flaeche, punkte, farbe)
    if kontur is not None:
        gfx.aapolygon(flaeche, punkte, kontur)
    else:
        gfx.aapolygon(flaeche, punkte, farbe)


def mischen(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def feld_mitte(x, y):
    """Pixel-Mitte eines Feldes (x, y darf auch eine Kommazahl sein)."""
    return (OX + x * ZELLE + ZELLE / 2, OY + y * ZELLE + ZELLE / 2)


def neues_futter(schlange):
    """Sucht ein freies Feld. Felder am Rand werden seltener gewählt, aber nicht nie."""
    besetzt = set(schlange)
    felder, gewichte = [], []
    for x in range(SPALTEN):
        for y in range(ZEILEN):
            if (x, y) in besetzt:
                continue
            abstand = min(x, y, SPALTEN - 1 - x, ZEILEN - 1 - y)   # Felder bis zum Rand
            felder.append((x, y))
            gewichte.append(RAND_GEWICHTE[abstand] if abstand < len(RAND_GEWICHTE) else 1.0)
    return random.choices(felder, weights=gewichte)[0]


def neues_spiel():
    mx, my = SPALTEN // 2, ZEILEN // 2
    schlange = [(mx, my), (mx - 1, my), (mx - 2, my), (mx - 3, my)]
    rest = [(mx - 4, my), (mx - 5, my), (mx - 6, my)]   # Felder, die der Schwanz gerade verlassen hat
    return schlange, rest, RECHTS, neues_futter(schlange), 0


# ---------- Text (gestochen scharf, zwischengespeichert) ----------
_text_speicher = {}


def scharfer_text(fenster, schrift, text, pos, farbe=WEISS, mitte=True, schatten=SCHWARZ, zoom=1.0):
    """Gestochen scharfe Schrift mit präzisem 1-2px Schlagschatten statt matschiger Kontur."""
    schluessel = (id(schrift), text, farbe, schatten)
    flaeche = _text_speicher.get(schluessel)
    if flaeche is None:
        bild = schrift.render(text, True, farbe)
        versatz = max(1, int(round(S(1.8))))
        flaeche = pygame.Surface((bild.get_width() + versatz * 2, bild.get_height() + versatz * 2), pygame.SRCALPHA)
        if schatten is not None:
            schatten_bild = schrift.render(text, True, schatten)
            flaeche.blit(schatten_bild, (versatz + versatz, versatz + versatz))
            flaeche.blit(schatten_bild, (versatz, versatz + versatz))
        flaeche.blit(bild, (versatz, versatz))
        if len(_text_speicher) > 300:
            _text_speicher.clear()
        _text_speicher[schluessel] = flaeche
    if abs(zoom - 1.0) > 0.005:
        flaeche = pygame.transform.smoothscale(
            flaeche,
            (max(1, int(round(flaeche.get_width() * zoom))), max(1, int(round(flaeche.get_height() * zoom))))
        )
    rect = flaeche.get_rect(center=(int(round(pos[0])), int(round(pos[1])))) if mitte \
        else flaeche.get_rect(midleft=(int(round(pos[0])), int(round(pos[1]))))
    fenster.blit(flaeche, rect)


# ---------- Hintergrund (wird nur EINMAL gemalt) ----------
def erstelle_hintergrund():
    bg = pygame.Surface((BREITE, HOEHE))
    fb, fh = SPALTEN * ZELLE, ZEILEN * ZELLE
    feld = pygame.Rect(OX, OY, fb, fh)

    # --- Ruhiger, dunkler Schiefer-Hintergrund ohne Kleinkram ---
    for y in range(LEISTE, HOEHE):
        t = (y - LEISTE) / max(1, HOEHE - LEISTE)
        pygame.draw.line(bg, mischen(BG_OBEN, BG_UNTEN, t), (0, y), (BREITE, y))

    # --- Sauberes Stein-Spielfeld mit klaren Schachbrett-Quadraten ---
    spielfeld = pygame.Surface((fb, fh), pygame.SRCALPHA)
    for x in range(SPALTEN):
        for y in range(ZEILEN):
            farbe = FELD_HELL if (x + y) % 2 == 0 else FELD_DUNKEL
            pygame.draw.rect(spielfeld, farbe, (x * ZELLE, y * ZELLE, ZELLE, ZELLE))

    # Feines, ruhiges Fugenraster
    fugen_farbe = (21, 28, 24, 150)
    for x in range(1, SPALTEN):
        pygame.draw.line(spielfeld, fugen_farbe, (x * ZELLE, 0), (x * ZELLE, fh), 1)
    for y in range(1, ZEILEN):
        pygame.draw.line(spielfeld, fugen_farbe, (0, y * ZELLE), (fb, y * ZELLE), 1)

    # Sauberer Innenrand
    rund_innen = max(6, int(round(S(10))))
    maske = pygame.Surface((fb, fh), pygame.SRCALPHA)
    pygame.draw.rect(maske, (255, 255, 255, 255), maske.get_rect(), border_radius=rund_innen)
    spielfeld.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    # --- Scharfer, massiver Stein- & Eisenrahmen ---
    rahmen_dicke = max(10, int(round(S(16))))
    aussen = feld.inflate(rahmen_dicke * 2, rahmen_dicke * 2)
    rund_aussen = rund_innen + rahmen_dicke

    # Klarer Schlagschatten hinter dem Rahmen
    schatten = pygame.Surface((aussen.width + int(S(24)), aussen.height + int(S(24))), pygame.SRCALPHA)
    pygame.draw.rect(schatten, (0, 0, 0, 140), schatten.get_rect(), border_radius=rund_aussen + int(S(6)))
    bg.blit(schatten, (aussen.left - int(S(12)), aussen.top - int(S(6))))

    # Äußere dunkle Kontur + Stein-Körper + helle Fase oben/links
    pygame.draw.rect(bg, STEIN_DUNKEL, aussen.inflate(6, 6), border_radius=rund_aussen + 3)
    pygame.draw.rect(bg, STEIN, aussen, border_radius=rund_aussen)
    pygame.draw.rect(bg, STEIN_HELL, aussen, max(2, int(round(S(2)))), border_radius=rund_aussen)

    # Saubere Quader-Fugen im Steinrahmen
    quader = max(48, ZELLE * 2)
    fugen_breite = max(2, int(round(S(2))))
    for x in range(aussen.left + quader, aussen.right - quader // 2, quader):
        pygame.draw.line(bg, STEIN_FUGE, (x, aussen.top + 3), (x, feld.top - 2), fugen_breite)
        pygame.draw.line(bg, STEIN_FUGE, (x + quader // 2, feld.bottom + 2), (x + quader // 2, aussen.bottom - 3), fugen_breite)
    for y in range(aussen.top + quader, aussen.bottom - quader // 2, quader):
        pygame.draw.line(bg, STEIN_FUGE, (aussen.left + 3, y), (feld.left - 2, y), fugen_breite)
        pygame.draw.line(bg, STEIN_FUGE, (feld.right + 2, y + quader // 2), (aussen.right - 3, y + quader // 2), fugen_breite)

    # Spielfeld einsetzen + scharfe Innenkante
    bg.blit(spielfeld, feld)
    pygame.draw.rect(bg, STEIN_DUNKEL, feld.inflate(4, 4), max(2, int(round(S(3)))), border_radius=rund_innen + 2)
    pygame.draw.rect(bg, FELD_KANTE, feld, 1, border_radius=rund_innen)

    # Klare, kantige Eckbeschläge aus Eisen
    eck_r = max(8, int(round(S(11))))
    for cx, cy in (
        (aussen.left + rahmen_dicke // 2 + 2, aussen.top + rahmen_dicke // 2 + 2),
        (aussen.right - rahmen_dicke // 2 - 2, aussen.top + rahmen_dicke // 2 + 2),
        (aussen.left + rahmen_dicke // 2 + 2, aussen.bottom - rahmen_dicke // 2 - 2),
        (aussen.right - rahmen_dicke // 2 - 2, aussen.bottom - rahmen_dicke // 2 - 2),
    ):
        kreis(bg, EISEN_DUNKEL, (cx, cy), eck_r + S(2))
        kreis(bg, EISEN, (cx, cy), eck_r)
        kreis(bg, EISEN_HELL, (cx - S(2.5), cy - S(2.5)), eck_r * 0.42)

    # --- Ruhige, dunkle Statusleiste oben mit scharfer Eisenkante ---
    for y in range(LEISTE):
        pygame.draw.line(bg, mischen(LEISTE_OBEN, LEISTE_UNTEN, y / max(1, LEISTE)), (0, y), (BREITE, y))
    kante_h = max(3, int(round(S(4))))
    pygame.draw.rect(bg, EISEN_DUNKEL, (0, LEISTE - kante_h - 2, BREITE, kante_h + 2))
    pygame.draw.rect(bg, EISEN, (0, LEISTE - kante_h, BREITE, max(2, kante_h - 1)))
    pygame.draw.line(bg, EISEN_HELL, (0, LEISTE - kante_h), (BREITE, LEISTE - kante_h), 1)

    return bg.convert()


def erstelle_overlay(breite, hoehe):
    """Ruhiges, kontrastreiches Dialogfenster für Start/Pause/Game Over (einmal vorbereitet)."""
    flaeche = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
    rund_innen = max(6, int(round(S(10))))
    pygame.draw.rect(flaeche, (6, 8, 10, 165), (OX, OY, SPALTEN * ZELLE, ZEILEN * ZELLE),
                     border_radius=rund_innen)
    b, h = int(round(S(breite))), int(round(S(hoehe)))
    box = pygame.Rect(0, 0, b, h)
    box.center = (BREITE // 2, OY + ZEILEN * ZELLE // 2)
    rund = max(10, int(round(S(14))))
    pygame.draw.rect(flaeche, (0, 0, 0, 150), box.move(0, int(round(S(6)))), border_radius=rund)
    pygame.draw.rect(flaeche, (22, 25, 30, 248), box, border_radius=rund)
    pygame.draw.rect(flaeche, EISEN_DUNKEL + (255,), box, max(3, int(round(S(5)))), border_radius=rund)
    pygame.draw.rect(flaeche, EISEN + (255,), box.inflate(-int(round(S(4))), -int(round(S(4)))),
                     max(2, int(round(S(2)))), border_radius=max(6, rund - 2))
    pygame.draw.rect(flaeche, EISEN_HELL + (140,), box.inflate(-int(round(S(8))), -int(round(S(8)))),
                     1, border_radius=max(4, rund - 4))
    for ecke in (box.topleft, box.topright, box.bottomleft, box.bottomright):
        ex = ecke[0] + (S(14) if ecke[0] == box.left else -S(14))
        ey = ecke[1] + (S(14) if ecke[1] == box.top else -S(14))
        kreis(flaeche, EISEN_DUNKEL + (255,), (ex, ey), S(4.2))
        kreis(flaeche, EISEN_HELL + (255,), (ex - S(1), ey - S(1)), S(2))
    return flaeche


# ---------- Spielfiguren ----------
def zeichne_apfel(fenster, mitte, zeit, r):
    """Apfel: scharf, ohne Rand, ohne Schatten, ohne Leuchten darunter."""
    cx, cy = mitte
    cy += math.sin(zeit * 4) * S(2.0)

    # Klare rote Apfelfrucht ohne Kontur
    kreis(fenster, APFEL_DUNKEL, (cx, cy), r)
    kreis(fenster, APFEL, (cx - r * 0.10, cy - r * 0.12), r * 0.88)
    kreis(fenster, APFEL_GLANZ, (cx - r * 0.34, cy - r * 0.34), r * 0.26)

    # Kurzer Stiel und kleines Blatt ohne Kontur
    pygame.draw.line(fenster, STIEL, (cx, cy - r * 0.78), (cx + S(1.8), cy - r - S(5)), max(2, int(round(S(3)))))
    bx, by = cx + S(2.2), cy - r - S(2.5)
    vieleck(
        fenster,
        BLATT,
        [(bx, by), (bx + r * 0.48, by - r * 0.42), (bx + r * 0.98, by - r * 0.12), (bx + r * 0.50, by + r * 0.12)],
        BLATT,
    )


def zeichne_schlange(fenster, punkte, pfad, richtung, zeit, tot, wellen, futter_pos):
    """punkte = Pixel-Mittelpunkte der Glieder, Kopf zuerst. Sauber, ohne Zacken/Stacheln."""
    n = len(punkte)
    grund = ZELLE * 0.41

    def radius(i):
        anteil = i / max(n - 1, 1)
        r = grund * (1 - 0.54 * anteil ** 1.6)          # Schwanz verjüngt sich sauber
        for w in wellen:                                 # Beule nach dem Fressen
            r += grund * 0.32 * max(0.0, 1 - abs(i - w))
        return r

    # Viele Kreise genau entlang der Spur (nur von Feldmitte zu Feldmitte, nie quer)
    proben = []
    schritt = 0.18
    d = n - 1
    while d > 0:
        x, y = pfad(d)
        proben.append((x, y, radius(d), d / max(n - 1, 1)))
        d -= schritt
    proben.append((punkte[0][0], punkte[0][1], radius(0), 0.0))

    # Scharfe dunkle Kontur, klarer Körperverlauf und dezenter Rückenstreifen
    kontur_dicke = max(2.0, S(2.8))
    for x, y, r, _ in proben:
        kreis(fenster, KONTUR, (x, y), r + kontur_dicke, glatt=True)

    farben = [mischen(KOPF_FARBE, SCHWANZ_FARBE, a) for _, _, _, a in proben]
    for (x, y, r, _), f in zip(proben, farben):
        kreis(fenster, f, (x, y), r, glatt=True)
    for (x, y, r, _), f in zip(proben, farben):
        kreis(fenster, mischen(f, RUECKEN_LICHT, 0.24), (x - r * 0.16, y - r * 0.22), r * 0.46, glatt=False)

    # ---------- Drachenkopf mit Hörnern ----------
    hx, hy = punkte[0]
    dx, dy = richtung
    px, py = -dy, dx                                    # senkrecht zur Blickrichtung
    kr = grund * 1.24
    sx, sy = hx + dx * S(6.5), hy + dy * S(6.5)         # kantige Schnauze

    # Kräftige, geschwungene Knochen-Hörner nach hinten
    for s in (1, -1):
        basis1 = (hx + dx * kr * 0.12 + px * kr * 0.52 * s, hy + dy * kr * 0.12 + py * kr * 0.52 * s)
        basis2 = (hx - dx * kr * 0.68 + px * kr * 0.52 * s, hy - dy * kr * 0.68 + py * kr * 0.52 * s)
        knick = (hx - dx * kr * 1.12 + px * kr * 1.42 * s, hy - dy * kr * 1.12 + py * kr * 1.42 * s)
        spitze = (hx - dx * kr * 2.15 + px * kr * 1.32 * s, hy - dy * kr * 2.15 + py * kr * 1.32 * s)
        mitte_basis = ((basis1[0] + basis2[0]) / 2, (basis1[1] + basis2[1]) / 2)

        vieleck(fenster, KONTUR, [
            (basis1[0] + px * S(2) * s, basis1[1] + py * S(2) * s),
            (knick[0] + px * S(2.5) * s, knick[1] + py * S(2.5) * s),
            (spitze[0] - dx * S(2.5), spitze[1] - dy * S(2.5)),
            (basis2[0] - dx * S(2), basis2[1] - dy * S(2)),
        ], KONTUR)
        vieleck(fenster, HORN_SCHATTEN, [basis1, knick, spitze, basis2], HORN_DUNKEL)
        vieleck(fenster, HORN, [basis1, knick, spitze, mitte_basis], HORN_DUNKEL)

    # Gespaltene Zunge schnellt ab und zu raus
    if not tot and (zeit % 1.8) < 0.22:
        raus = math.sin((zeit % 1.8) / 0.22 * math.pi)
        laenge = kr * 0.82 + S(12) * raus
        start = (sx + dx * kr * 0.6, sy + dy * kr * 0.6)
        ende = (sx + dx * laenge, sy + dy * laenge)
        pygame.draw.line(fenster, ZUNGE, start, ende, max(2, int(round(S(2.8)))))
        for s in (1, -1):
            pygame.draw.line(
                fenster,
                ZUNGE,
                ende,
                (ende[0] + dx * S(5) + px * S(3.8) * s, ende[1] + dy * S(5) + py * S(3.8) * s),
                max(2, int(round(S(2.2)))),
            )

    # Kopf: markanter Schädel + kantige Schnauze
    schnauze = [
        (sx + dx * kr * 1.16, sy + dy * kr * 1.16),
        (sx + px * kr * 0.74, sy + py * kr * 0.74),
        (hx - dx * kr * 0.22, hy - dy * kr * 0.22),
        (sx - px * kr * 0.74, sy - py * kr * 0.74),
    ]
    kreis(fenster, KONTUR, (hx, hy), kr + kontur_dicke, glatt=True)
    vieleck(fenster, KONTUR, [(x + (x - sx) * 0.13, y + (y - sy) * 0.13) for x, y in schnauze], KONTUR)
    kreis(fenster, KOPF_FARBE, (hx, hy), kr, glatt=True)
    vieleck(fenster, KOPF_FARBE, schnauze, KOPF_FARBE)
    kreis(fenster, mischen(KOPF_FARBE, RUECKEN_LICHT, 0.26), (hx - kr * 0.18, hy - kr * 0.26), kr * 0.48, glatt=False)

    # Nasenlöcher (scharfe Schlitze)
    for s in (1, -1):
        nx = sx + dx * kr * 0.56 + px * S(3.4) * s
        ny = sy + dy * kr * 0.56 + py * S(3.4) * s
        pygame.draw.line(
            fenster,
            KONTUR,
            (nx - dx * S(2.2), ny - dy * S(2.2)),
            (nx + dx * S(1.0), ny + dy * S(1.0)),
            max(2, int(round(S(2.2)))),
        )

    # Grimmige Reptilienaugen: scharf geschnitten, zusammengekniffen, mit Schlitzpupille
    zx, zy = futter_pos[0] - hx, futter_pos[1] - hy
    laenge = math.hypot(zx, zy) or 1
    blick = (zx / laenge * S(1.1), zy / laenge * S(1.1))
    blinzeln = (zeit % 4.0) < 0.12
    er = S(5.2)
    for s in (1, -1):
        ax = hx + dx * S(3) + px * kr * 0.47 * s
        ay = hy + dy * S(3) + py * kr * 0.47 * s
        kreis(fenster, KONTUR, (ax, ay), er + S(2.0), glatt=True)
        if tot:   # X-Augen bei Game Over
            kreis(fenster, (186, 178, 146), (ax, ay), er, glatt=True)
            for a, b in (((-2.8, -2.8), (2.8, 2.8)), ((-2.8, 2.8), (2.8, -2.8))):
                pygame.draw.line(
                    fenster,
                    KONTUR,
                    (ax + S(a[0]), ay + S(a[1])),
                    (ax + S(b[0]), ay + S(b[1])),
                    max(2, int(round(S(2.5)))),
                )
            continue
        if blinzeln:
            kreis(fenster, KOPF_FARBE, (ax, ay), er, glatt=True)
        else:
            kreis(fenster, AUGE, (ax, ay), er, glatt=True)
            mx, my = ax + blick[0], ay + blick[1]
            vieleck(
                fenster,
                KONTUR,
                [
                    (mx + dx * er * 0.85, my + dy * er * 0.85),
                    (mx + px * er * 0.26, my + py * er * 0.26),
                    (mx - dx * er * 0.85, my - dy * er * 0.85),
                    (mx - px * er * 0.26, my - py * er * 0.26),
                ],
                KONTUR,
            )
        # Scharfe Brauenkante für den grimmigen Blick
        ox_, oy_ = px * s, py * s
        p1 = (ax + dx * er * 0.45 - ox_ * er * 1.3, ay + dy * er * 0.45 - oy_ * er * 1.3)
        p2 = (ax - dx * er * 1.2 + ox_ * er * 1.1, ay - dy * er * 1.2 + oy_ * er * 1.1)
        p3 = (p2[0] - dx * er * 0.8, p2[1] - dy * er * 0.8)
        p4 = (p1[0] - dx * er * 2.2, p1[1] - dy * er * 2.2)
        vieleck(fenster, KOPF_FARBE, [p1, p2, p3, p4], KOPF_FARBE)
        pygame.draw.line(fenster, KONTUR, p1, p2, max(3, int(round(S(3.8)))))


# ---------- Hauptprogramm ----------
def main():
    pygame.init()
    info = pygame.display.Info()
    groesse = (info.current_w, info.current_h)
    # Vollbild mit VSync (Bild synchron zum Monitor -> kein Ruckeln/Zerreißen)
    try:
        fenster = pygame.display.set_mode(groesse, pygame.FULLSCREEN | pygame.SCALED, vsync=1)
        vsync = True
    except pygame.error:
        fenster = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        vsync = False
    pygame.display.set_caption("Drachen-Snake")
    pygame.mouse.set_visible(False)
    pygame.event.set_allowed([pygame.QUIT, pygame.KEYDOWN])
    setze_groesse(*fenster.get_size())

    # Alles Unveränderliche nur einmal vorbereiten
    hintergrund = erstelle_hintergrund()
    overlay_start = erstelle_overlay(470, 260).convert_alpha()
    overlay_pause = erstelle_overlay(330, 145).convert_alpha()
    overlay_vorbei = erstelle_overlay(480, 275).convert_alpha()
    uhr = pygame.time.Clock()

    # Klare, gestochen scharfe Systemschrift auf macOS
    schriftart = "avenirnext,sfprodisplay,helveticaneue,arial"
    schrift = pygame.font.SysFont(schriftart, int(round(S(27))), bold=True)
    klein = pygame.font.SysFont(schriftart, int(round(S(19))), bold=True)
    gross = pygame.font.SysFont(schriftart, int(round(S(56))), bold=True)

    schlange, rest, richtung, futter, punkte = neues_spiel()
    puffer = []                # gedrückte Richtungen, die noch ausgeführt werden
    highscore = 0
    zustand = "start"          # "start", "spiel", "pause", "vorbei"
    timer = 0.0                # Zeit seit dem letzten Schritt
    zeit = 0.0
    wellen = []                # "Beulen" im Bauch nach dem Fressen
    punkte_pop = 0.0           # Punktzahl hüpft kurz beim Fressen
    vorher_richtung = richtung  # Richtung, mit der die Schlange ins aktuelle Startfeld kam
    letzter_schritt_gegessen = True   # True = letzten Schritt nicht nachträglich ändern

    tasten = {
        pygame.K_UP: OBEN, pygame.K_w: OBEN,
        pygame.K_DOWN: UNTEN, pygame.K_s: UNTEN,
        pygame.K_LEFT: LINKS, pygame.K_a: LINKS,
        pygame.K_RIGHT: RECHTS, pygame.K_d: RECHTS,
    }

    def gegenteil(a, b):
        return a[0] + b[0] == 0 and a[1] + b[1] == 0

    def frei(feld, koerper):
        return 0 <= feld[0] < SPALTEN and 0 <= feld[1] < ZEILEN and feld not in koerper

    def schritt(neue_richtung):
        """Ein Feld weiter. Gibt False zurück, wenn die Schlange gegen etwas gefahren ist."""
        nonlocal richtung, vorher_richtung, futter, punkte, punkte_pop, letzter_schritt_gegessen
        kopf = schlange[0]
        neuer_kopf = (kopf[0] + neue_richtung[0], kopf[1] + neue_richtung[1])
        if not frei(neuer_kopf, schlange[:-1]):
            return False
        vorher_richtung, richtung = richtung, neue_richtung
        schlange.insert(0, neuer_kopf)
        if neuer_kopf == futter:
            punkte += 1
            punkte_pop = 1.0
            wellen.append(0.0)
            futter = neues_futter(schlange)
            letzter_schritt_gegessen = True
        else:
            rest.insert(0, schlange.pop())
            del rest[4:]
            letzter_schritt_gegessen = False
        return True

    def schritt_zuruecknehmen():
        """Macht den letzten Schritt rückgängig (nur wenn dabei nichts gefressen wurde)."""
        nonlocal richtung
        schlange.pop(0)
        schlange.append(rest.pop(0))
        richtung = vorher_richtung

    def spur_punkt(d):
        """Punkt auf der Spur, d Felder hinter dem echten Kopf. Läuft nur über Feldmitten."""
        spur = schlange + rest
        i = int(d)
        if i >= len(spur) - 1:
            return spur[-1]
        f = d - i
        (ax, ay), (bx, by) = spur[i], spur[i + 1]
        return (ax + (bx - ax) * f, ay + (by - ay) * f)

    while True:
        dt = (uhr.tick(240) if vsync else uhr.tick(60)) / 1000
        dt = min(dt, 0.05)
        zeit += dt
        tempo = min(START_TEMPO + punkte // PUNKTE_PRO_STUFE, MAX_TEMPO)
        schrittzeit = 1 / tempo

        # ---------- Eingaben ----------
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                pygame.quit()
                sys.exit()
            if event.type != pygame.KEYDOWN:
                continue

            if zustand in ("start", "vorbei") and event.key == pygame.K_SPACE:
                schlange, rest, richtung, futter, punkte = neues_spiel()
                vorher_richtung = richtung
                letzter_schritt_gegessen = True
                puffer.clear()
                wellen.clear()
                timer = schrittzeit          # erster Schritt sofort -> kein Ruck am Anfang
                zustand = "spiel"
            elif event.key == pygame.K_p and zustand in ("spiel", "pause"):
                zustand = "pause" if zustand == "spiel" else "spiel"
            elif zustand == "spiel" and event.key in tasten:
                neu = tasten[event.key]
                letzte = puffer[-1] if puffer else richtung
                if neu == letzte or gegenteil(neu, letzte) or len(puffer) >= 3:
                    continue
                # Taste etwas zu spät gedrückt (Kopf hat die Feldmitte gerade erst verlassen)?
                # Dann die Kurve noch an dieser Feldmitte machen -> fühlt sich sofort an.
                if (not puffer and timer < SPAETE_KURVE * schrittzeit and not letzter_schritt_gegessen
                        and not gegenteil(neu, vorher_richtung)):
                    original = richtung
                    schritt_zuruecknehmen()
                    if schritt(neu):
                        continue
                    schritt(original)            # ging nicht -> alles wie vorher
                puffer.append(neu)

        # ---------- Spiellogik (gleichmäßiges Tempo) ----------
        if zustand == "spiel":
            timer += dt
            wellen[:] = [w + dt * tempo for w in wellen if w < len(schlange) + 1]
            while timer >= schrittzeit and zustand == "spiel":
                timer -= schrittzeit
                if not schritt(puffer.pop(0) if puffer else richtung):
                    zustand = "vorbei"
                    highscore = max(highscore, punkte)
                    timer = schrittzeit          # Kopf bleibt genau im letzten Feld stehen
        punkte_pop = max(0.0, punkte_pop - dt * 3)

        # Bild: Kopf gleitet gleichmäßig vom vorigen Feld ins aktuelle Feld
        rueckstand = 1.0 - min(timer / schrittzeit, 1.0) if zustand != "start" else 0.0
        pixel_punkte = [feld_mitte(*spur_punkt(i + rueckstand)) for i in range(len(schlange))]

        def pfad(d):
            return feld_mitte(*spur_punkt(d + rueckstand))

        # Blickrichtung des gezeichneten Kopfes = Richtung der Strecke, auf der er gerade ist
        spur = schlange + rest
        kopf_richtung = (spur[0][0] - spur[1][0], spur[0][1] - spur[1][1]) if rueckstand > 0 else richtung

        # ---------- Zeichnen ----------
        fenster.blit(hintergrund, (0, 0))
        futter_mitte = feld_mitte(*futter)
        zeichne_apfel(fenster, futter_mitte, zeit, ZELLE * 0.35)
        zeichne_schlange(fenster, pixel_punkte, pfad, kopf_richtung, zeit,
                         zustand == "vorbei", wellen, futter_mitte)

        # Punkteleiste
        rand = S(36)
        leiste_mitte = LEISTE // 2 - int(round(S(2)))
        zeichne_apfel(fenster, (rand + S(12), leiste_mitte + S(2)), 0, ZELLE * 0.30)
        scharfer_text(fenster, schrift, str(punkte), (rand + S(40), leiste_mitte),
                      WEISS, mitte=False, zoom=1 + 0.35 * punkte_pop)
        rekord = f"REKORD  {highscore}"
        scharfer_text(fenster, schrift, rekord,
                      (BREITE - rand - schrift.size(rekord)[0], leiste_mitte), GOLD, mitte=False)
        scharfer_text(fenster, klein, "ESC = BEENDEN", (BREITE // 2, leiste_mitte), TEXT_GEDIMMT)

        mitte_y = OY + ZEILEN * ZELLE // 2
        mx = BREITE // 2
        if zustand == "start":
            fenster.blit(overlay_start, (0, 0))
            scharfer_text(fenster, gross, "DRACHEN-SNAKE", (mx, mitte_y - S(62)), GOLD_HELL)
            scharfer_text(fenster, schrift, "LEERTASTE = START", (mx, mitte_y + S(14)), WEISS)
            scharfer_text(fenster, klein, "PFEILTASTEN / WASD   ·   P = PAUSE", (mx, mitte_y + S(68)), TEXT_GEDIMMT)
        elif zustand == "pause":
            fenster.blit(overlay_pause, (0, 0))
            scharfer_text(fenster, gross, "PAUSE", (mx, mitte_y), GOLD)
        elif zustand == "vorbei":
            fenster.blit(overlay_vorbei, (0, 0))
            scharfer_text(fenster, gross, "GAME OVER", (mx, mitte_y - S(66)), (236, 56, 44))
            scharfer_text(fenster, schrift, f"PUNKTE: {punkte}", (mx, mitte_y + S(2)), WEISS)
            if punkte > 0 and punkte == highscore:
                scharfer_text(fenster, klein, "NEUER REKORD!", (mx, mitte_y + S(44)), GOLD_HELL)
            scharfer_text(fenster, klein, "LEERTASTE = NOCHMAL", (mx, mitte_y + S(86)), TEXT_GEDIMMT)

        pygame.display.flip()


if __name__ == "__main__":
    main()
