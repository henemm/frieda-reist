"""Neuerungen der Software für „Was ist neu“ (#769): die eine Liste, sie gilt für alle Reisen und Instanzen.

Eine Zeile je Neuerung, die Nutzer:innen sehen: die nächste Nummer (nie neu vergeben) und das Datum. Titel und Satz stehen als
neuerung.<nr>.titel und neuerung.<nr>.text in jeder Sprachdatei. Wann ein Eintrag Pflicht ist, prüft tests/test_neuerungen.py."""
import texte

LISTE = [
    (1, "2026-11-21"),
    (2, "2026-11-23"),
    (3, "2026-11-24"),
    (4, "2026-12-27"),
    (5, "2026-12-28"),
    (6, "2026-12-28"),
    (7, "2026-12-28"),
]


def fuer_seite():
    """Für Seite und Service Worker, neueste zuerst: [{nr, datum, texte: {<sprache>: {titel, text}}}]. Alle Sprachen, damit auch die
    Neuerungen einer wartenden Version in der Sprache der laufenden Seite erscheinen."""
    return [{"nr": nr, "datum": datum, "texte": {k: {teil: texte.t(k, f"neuerung.{nr}.{teil}") for teil in ("titel", "text")}
                                                 for k in texte.sprachen()}} for nr, datum in sorted(LISTE, reverse=True)]
