# Adversary Dialog — 776-zeitgrenze
Spec: docs/specs/fast/fix-776-zeitgrenze.md
Datum: 2026-12-28 00:47

## Checkliste
- [x] **AC-1:** Antwortet der Server nie oder nur mit dem Kopf ohne Inhalt, bricht eine Anfrage der Reiseseite nach 10 s ab, die vorhandene Fehlermeldung erscheint, der Knopf ist wieder bedienbar und die Eingabe steht noch da. — Beleg: test_aufgabe_bricht_nach_10_s_ab_und_eingabe_bleibt[nie,kopf]
- [x] **AC-2:** Belege werden erst nach 120 s abgebrochen; Reise-Status und Foto-Anfragen erst nach 200 s, sodass eine Antwort des Dienstes nach 150 s noch ankommt. — Beleg: test_antwort_nach_150_s_kommt_noch_an
- [x] **AC-3:** Konto-App, Hochladeseite der App und Hochlade-Link brechen hängende Anfragen ebenso ab und zeigen eine verständliche Meldung statt eines technischen Fehlertexts. — Beleg: test_konto_app_bricht_nach_10_s_ab
- [x] **AC-4:** Hängt der Seitenaufruf im Service Worker, erscheint nach 10 s der gespeicherte Stand; hängt die Prüfung auf eine neue Version, bleibt der Knopf im Fuß nicht auf „wird geprüft“ stehen. — Beleg: test_worker_seitenaufruf_mit_unvollstaendigem_inhalt_zeigt_den_gespeicherten_stand
- [x] **AC-5:** Wird dieselbe Aufgabe, Rückmeldung, derselbe Beleg oder dasselbe Foto mit derselben Kennung erneut gesendet, auch nach mehr als 10 min, gibt der Dienst den vorhandenen Eintrag zurück und legt keinen zweiten an. — Beleg: test_wiederholung_auch_nach_tagen_gibt_vorhandenen_eintrag
- [x] **AC-6:** Treffen zwei Anfragen mit derselben Kennung gleichzeitig ein (die erste kommt nach dem Abbruch doch noch an), entsteht genau ein Eintrag; ein zweiter Klick während des Sendens löst keine zweite Anfrage aus. — Beleg: test_gleichzeitig_mit_derselben_kennung_genau_ein_eintrag
- [x] **AC-9:** Nach einem Abbruch sendet die Seite beim Nochmal mit unverändertem Inhalt dieselbe Kennung; nach Erfolg oder geändertem Inhalt eine neue. — Beleg: test_kennung_uebersteht_ausgang_und_neuladen
- [x] **AC-10:** Anfragen ohne Kennung oder mit unbrauchbarer Kennung werden wie bisher angenommen. — Beleg: test_ohne_oder_mit_unbrauchbarer_kennung_wie_bisher
- [x] **AC-7:** Bestehende Tests bleiben grün; die neuen Tests mit hängender Antwort sind vorher rot. — Beleg: AC-7 Gesamtlauf der Hauptsitzung
- [ ] **AC-8 (nachgelagert):** Nach dem Freischalten bricht auf der echten Instanz eine künstlich hängende Anfrage mit dem Testzugang nach rund 10 s mit Meldung ab. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Beweise je Kriterium. Eigene gezielte Läufe: test_kennung_776, test_zeitgrenze_776, test_stand: 152 passed, 0 übersprungen; 631 passed in den angrenzenden Dateien (-n 4). Rot vorher: red-targeted.txt 95 failed, 33 passed.
**Implementierer:**
AC-1: anfrage() bricht nach GRENZE ab und liest den Inhalt in derselben Frist; test_aufgabe_bricht_nach_10_s_ab_und_eingabe_bleibt[nie,kopf], test_rueckmeldung_geht_nach_10_s_in_den_ausgang, test_alle_abfragen_beim_start_enden_nach_10_s grün.
AC-2: test_beleg_erst_nach_120_s, test_foto_erst_nach_200_s_angekommene_nicht_erneut, test_foto_entfernen_erst_nach_200_s, test_status_erst_nach_200_s, test_antwort_nach_150_s_kommt_noch_an grün.
AC-3: test_hochladeseiten_brechen_ab_mit_verstaendlicher_meldung[link,app x nie,kopf], test_konto_app_bricht_nach_10_s_ab grün.
AC-5: test_wiederholung_auch_nach_tagen_gibt_vorhandenen_eintrag, test_foto_wiederholt_und_andere_person grün.
AC-6: test_gleichzeitig_mit_derselben_kennung_genau_ein_eintrag, test_foto_gleichzeitig_genau_eins, test_zweiter_klick_* grün.
AC-9: test_kennung_der_aufgabe, test_kennung_uebersteht_neuladen, test_kennung_uebersteht_ausgang_und_neuladen grün.
AC-10: test_ohne_oder_mit_unbrauchbarer_kennung_wie_bisher grün.
Code reference: engine/vorlage.html:1322
Code reference: engine/rueckmeldungen.py:662
Code reference: engine/schreiben.py:5513
Code reference: engine/belege.py:122
Code reference: engine/app/konto.js:156
Code reference: engine/hochladen_app.html:114
Code reference: engine/sw.vorlage.js:42

### Runde 2
**Adversary:** Gezielte Angriffe mit eigenen Proben (Probedateien danach entfernt): Wiederholung nach Zurückziehen/Entfernen, Seitenaufruf nur mit Kopf, Kennung ohne Ablauf, Konto-App.

Finding F001 (HIGH, edge_case, verlorene Eingabe)
Code reference: engine/rueckmeldungen.py:1666
Code reference: engine/schreiben.py:5519
Description: Die Suche nach der Kennung beachtet zurueckgezogen (Beleg) und status entfernt (Foto) nicht. Ablauf: Anfrage kommt an, Seite bricht ab, die Person zieht den sichtbar gewordenen Eintrag zurück oder entfernt das Foto und wählt dieselbe Datei erneut. Die Kennung liegt noch in localStorage, der Dienst antwortet mit Erfolg, gespeichert wird nichts, das Foto-Blatt meldet "hochgeladen".
Beleg der Probe: Foto: weg 200, zweites Senden 200 {'ok': True, 'id': 'BI-10', 'vorhanden': True}, Status 'entfernt'. Beleg: 201 dann 200 D-01 mit zurueckgezogen gesetzt, weiterhin 1 Eintrag.
Remediation: zurückgezogene und entfernte Einträge in zur_kennung-Aufruf für Belege und in bild_vorhanden überspringen (Tests dazu).

Finding F002 (MEDIUM, spec_violation)
Code reference: engine/sw.vorlage.js:163
Description: abrufen() ohne weiter löscht den Zeitgeber, sobald der Kopf da ist. Ein nicht gespeicherter Seitenaufruf, dessen Server nur den Kopf schickt, hängt endlos; der gespeicherte Stand erscheint nicht (AC-4).
Beleg der Probe (node:vm, sw.js mit Netz "nur Kopf"): PROBE nav-kopf 200 BODY HAENGT Zeitgeber [10000]. Kein Test deckt "kopf" für den Seitenaufruf ab. Betrifft nur Seitenaufrufe ohne Treffer im Speicher.
Remediation: beim Seitenaufruf den Inhalt innerhalb der Frist lesen (weiter liest die Bytes und baut die Antwort neu).

Finding F003 (LOW, Spec-Klarstellung nötig)
Code reference: engine/vorlage.html:1332
Description: Eine nach Abbruch doch angekommene, nicht erneut gesendete Eingabe behält ihre Kennung unbegrenzt. Legt die Person Wochen später bewusst dieselbe Aufgabe (gleiche Felder) neu an, kommt die alte, womöglich erledigte, als Erfolg zurück. Frage: Soll eine Kennung verfallen oder erledigte Einträge nicht zählen?

Finding F004 (LOW, edge_case)
Code reference: engine/app/konto.js:216
Description: Der Knopf "Einschalten" ist jetzt gesperrt, serviceWorker.register und pushManager.subscribe (Zeile 174 bis 177) haben aber keine Grenze; hängen sie, bleibt der Knopf bis zum Neuladen gesperrt.

**Implementierer:** nicht widerlegt; kein vorhandener Test deckt F001 oder F002 ab.

### Runde 3
**Adversary:** Nachprüfung der Behebungen F001 bis F004 und ihrer Nebenwirkungen, eigene Proben (Probedateien danach entfernt).
**Implementierer:** Eigener Lauf test_kennung_776, test_zeitgrenze_776, test_stand: 174 passed. green-targeted.txt: 1053 passed (gezielte Auswahl, nicht der Gesamtlauf).

F001 behoben. Probe Foto nach Entfernen: erneutes Senden legt BI-11 an, Wiederholung gibt BI-11 (vorhanden). Probe Beleg nach Zurückziehen: D-02 neu, Wiederholung D-02, 2 Einträge. Keine Doppelung.
Code reference: engine/rueckmeldungen.py:662
Code reference: engine/schreiben.py:5513
Code reference: engine/belege.py:122
F002 behoben. Probe sw.js, Seitenaufruf nur mit Kopf: PROBE nav-kopf 200 gespeichert. AC-4 erfüllt: test_worker_seitenaufruf_mit_unvollstaendigem_inhalt_zeigt_den_gespeicherten_stand. Ohne gespeicherten Stand wird weiter gewartet (Klarstellung).
Code reference: engine/sw.vorlage.js:163
F003 behoben. Kennung verfällt nach 7 Tagen, Ausgang behält seine: test_gemerkte_kennung_verfaellt_nach_7_tagen.
Code reference: engine/vorlage.html:1330
F004 behoben. inZeit begrenzt die Browser-Schritte, nicht die Rückfrage. Meldet sich das Gerät nach der Grenze doch an, holt das nächste Öffnen es nach.
Code reference: engine/app/konto.js:166

Restfälle, alle LOW und hingenommen, kein Datenverlust (die Datei bleibt auf dem Gerät):
1. Offene Link- oder App-Seite: nach Entfernen anderswo meldet dieselbe Datei "fertig" ohne neues Senden; Neuladen behebt es. Die Abkürzung verhindert Doppelungen beim erneuten Wählen mehrerer Fotos.
Code reference: engine/hochladen_app.html:119
2. Aufgebrauchter Link nach Entfernen über den Konnektor: eine Wiederholung bekommt 201. Hochladen wäre mit diesem Link ohnehin nicht mehr möglich.
3. Konto-App bis 20 s (10 s Browser, 10 s Server): jeder Schritt hält die Grenze.

AC-7: Teil "vorher rot" belegt (red-targeted.txt 95 failed, 33 passed). Teil "bestehende Tests grün" nur gezielt belegt (1053 passed); der Gesamtlauf der Hauptsitzung steht aus, darum hier nicht abgehakt. Belegzitat nach grünem Gesamtlauf: "AC-7 Gesamtlauf der Hauptsitzung".

### Runde 4
**Adversary:** AC-7 Beweis: Gesamtlauf nach den Behebungen.
**Implementierer:** AC-7 Gesamtlauf der Hauptsitzung: engine/.venv/bin/python -m pytest -q -n 3 engine/tests, 4086 passed in 1693.84s, 0 failed. Ausgabe selbst geprüft; Ende 01:36, letzte Änderung der geprüften Quellen 00:53, also nach allen Behebungen. Vorher rot: red-targeted.txt 95 failed, 33 passed.
Code reference: engine/tests/test_zeitgrenze_776.py:102

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F001 (HIGH): erneutes Anhängen nach Zurückziehen oder Entfernen wird als Erfolg gemeldet, aber nicht gespeichert. F002 (MEDIUM): Seitenaufruf nur mit Kopf hängt im Service Worker (AC-4). F003, F004 LOW. AC-7 offen bis zum Gesamtlauf der Hauptsitzung, AC-8 nachgelagert.

## Geprüfte Dateien

- sha256:5c8f6e6947ce32adcc0d91535374f229b22c0f00bbc95505704c70eb13dc17ca  engine/app/konto.js
- sha256:c2c732f3d28c44a882835c9e901e48d80f3c617d9baa3ab8980ec7c842c14d50  engine/belege.py
- sha256:1c7e60bee9bed549760aebc3a40c1368b3e36587250f22cbfc95b19b8d1edebc  engine/hochladen_app.html
- sha256:dc671542fd809ea27219bbe5110117def0eb38669b88e66b648c0fd998f29fa6  engine/rueckmeldungen.py
- sha256:6e0db444defb95d266d88e17ba7e18ddd6c32ebc6dc6bdad9ca1def5aef53a1c  engine/schreiben.py
- sha256:2c620c187e012894ac6749b492f29678183c58b49bc618e1b0d727882c94b0bc  engine/sw.vorlage.js
- sha256:611a8a892fe08aad2563a4afcadf2afbe10c742e15bc378ac884ba7daf88832d  engine/vorlage.html

## Prüfbasis

- base: 59d322e5001ae8588304920861d5dd8fec9ed76f
- blob:bd836e93f81c90cf489cd4ba974edd7b54f6eff4  engine/app/konto.js
- blob:3d61203d58f8caae4552fc7d937388d496c5b2f3  engine/belege.py
- blob:009c26f007393489e0620456b9fc388cdd245596  engine/hochladen_app.html
- blob:a47e01cb56f14598bad7157c1edffa6df6f00582  engine/rueckmeldungen.py
- blob:75ec1b213bbdc8679f38b39ef3ef8d3136a98ddb  engine/schreiben.py
- blob:1f6e8cdb900090a3811620e21dc105cf45edb7cb  engine/sw.vorlage.js
- blob:b21a4dc96702af8809f7a450afcc1a4bcc76569e  engine/vorlage.html
- fp:defefa796b2a7cda51b0eca94bde92efa706eedca033f957a80b78ceb03ea69f  engine/app/konto.js
- fp:e395592abef262d360e4b229c32a855d703482c865047d349dcd054004fa5a01  engine/belege.py
- fp:9d104e6ca36ac4c24b5379c58f72723777dc1aefaa062269842c9df3bec4d58e  engine/hochladen_app.html
- fp:c826d4195ac030303c25db9afb43d5602628033ab16f544200756b59d2848d61  engine/rueckmeldungen.py
- fp:02d8cddfcdcf68acdee8ce3599399a6db75371dbfe637e2382cb6e58e44154e0  engine/schreiben.py
- fp:cc980f0544b5768911e912ca068997a9e34b576afd3a81aca47681dd750d8e86  engine/sw.vorlage.js
- fp:8dd1bdd72b346350eab4e3330da5525cbb6de7aef450e94b3a2c24e775b7c662  engine/vorlage.html

## Verdict
**VERIFIED**

F001 bis F004 behoben, keine neuen Befunde zu Acceptance Criteria, Datenverlust oder Doppelungen; drei Restfälle LOW. AC-1 bis AC-6, AC-9, AC-10 bewiesen. Vorbehalt: AC-7 gilt erst mit grünem Gesamtlauf der Hauptsitzung (ist er rot, gilt dieses Verdict nicht), AC-8 ist nachgelagert.

## Geprüfte Dateien

- sha256:7a55f446c2278d61f2149cde8e17b60ca1a94ee9238fa2299f1351226042609c  engine/app/konto.js
- sha256:c2c732f3d28c44a882835c9e901e48d80f3c617d9baa3ab8980ec7c842c14d50  engine/belege.py
- sha256:1c7e60bee9bed549760aebc3a40c1368b3e36587250f22cbfc95b19b8d1edebc  engine/hochladen_app.html
- sha256:0ca79a4e95d9f4f256875ee5f9e146874df37c2cddce6179b182d894e2694f1b  engine/rueckmeldungen.py
- sha256:adf17c48e2a5f3aa0949f254ee3b9e7cc9b7be0a64cfeb8dfced1334c661620b  engine/schreiben.py
- sha256:9635b0ac21cfddc106c43325a362161497dc308fe78500808eccf5bc952b4794  engine/sw.vorlage.js
- sha256:f5a35d354bd8b01ad4b79702490aeceec2be79aab94e56b899afba2c72c00625  engine/vorlage.html

## Prüfbasis

- base: 59d322e5001ae8588304920861d5dd8fec9ed76f
- blob:a17e12de689c470c2087de7c2096cb2c85925f0f  engine/app/konto.js
- blob:3d61203d58f8caae4552fc7d937388d496c5b2f3  engine/belege.py
- blob:009c26f007393489e0620456b9fc388cdd245596  engine/hochladen_app.html
- blob:2b5544e888d90c8ea28f6ee3b02668455fa10e3c  engine/rueckmeldungen.py
- blob:48688d42e7e89424d17c52a65266bedaa0df222e  engine/schreiben.py
- blob:94987cdc846f8cd1867aacbf90017cd789cdf492  engine/sw.vorlage.js
- blob:1c935a6297422a267aaaad69a965904ef99f7f97  engine/vorlage.html
- fp:b7feb9a5b4000e1d08e7db25fee9c9d42a53d8103c78bb06b1abfc2194fd7702  engine/app/konto.js
- fp:e395592abef262d360e4b229c32a855d703482c865047d349dcd054004fa5a01  engine/belege.py
- fp:9d104e6ca36ac4c24b5379c58f72723777dc1aefaa062269842c9df3bec4d58e  engine/hochladen_app.html
- fp:f4008627d37735b4ddc56904db390e9ac50d5f5dd66ffa909b82951d8fb3bd0c  engine/rueckmeldungen.py
- fp:5d5f33469c52694256b168e337856744fa1daf83dd4afc3fe4c9c59221d78cf0  engine/schreiben.py
- fp:394e155dd46fe3add3218e6f3ac4084feb5604fe37eb58b393452a3258da5a91  engine/sw.vorlage.js
- fp:9e2e9031ee58ca0f7e805be882f37a865a3acc8ead232ea896fa38a08614ff47  engine/vorlage.html

## Verdict
**VERIFIED**

AC-1 bis AC-7, AC-9, AC-10 bewiesen; AC-8 nachgelagert. Gesamtlauf 4086 passed, 0 failed; der Vorbehalt zu AC-7 ist erledigt. F001 bis F004 behoben, drei Restfälle LOW.

## Geprüfte Dateien

- sha256:7a55f446c2278d61f2149cde8e17b60ca1a94ee9238fa2299f1351226042609c  engine/app/konto.js
- sha256:c2c732f3d28c44a882835c9e901e48d80f3c617d9baa3ab8980ec7c842c14d50  engine/belege.py
- sha256:1c7e60bee9bed549760aebc3a40c1368b3e36587250f22cbfc95b19b8d1edebc  engine/hochladen_app.html
- sha256:0ca79a4e95d9f4f256875ee5f9e146874df37c2cddce6179b182d894e2694f1b  engine/rueckmeldungen.py
- sha256:adf17c48e2a5f3aa0949f254ee3b9e7cc9b7be0a64cfeb8dfced1334c661620b  engine/schreiben.py
- sha256:9635b0ac21cfddc106c43325a362161497dc308fe78500808eccf5bc952b4794  engine/sw.vorlage.js
- sha256:744770576b906623efd23423722f68e4ccafe024c69fd8d88ac4603156074d1e  engine/tests/test_zeitgrenze_776.py
- sha256:f5a35d354bd8b01ad4b79702490aeceec2be79aab94e56b899afba2c72c00625  engine/vorlage.html

## Prüfbasis

- base: 59d322e5001ae8588304920861d5dd8fec9ed76f
- blob:a17e12de689c470c2087de7c2096cb2c85925f0f  engine/app/konto.js
- blob:3d61203d58f8caae4552fc7d937388d496c5b2f3  engine/belege.py
- blob:009c26f007393489e0620456b9fc388cdd245596  engine/hochladen_app.html
- blob:2b5544e888d90c8ea28f6ee3b02668455fa10e3c  engine/rueckmeldungen.py
- blob:48688d42e7e89424d17c52a65266bedaa0df222e  engine/schreiben.py
- blob:94987cdc846f8cd1867aacbf90017cd789cdf492  engine/sw.vorlage.js
- blob:ca7c26e4eb5f9bc5a19519c60c3a78d5db04ec99  engine/tests/test_zeitgrenze_776.py
- blob:1c935a6297422a267aaaad69a965904ef99f7f97  engine/vorlage.html
- fp:b7feb9a5b4000e1d08e7db25fee9c9d42a53d8103c78bb06b1abfc2194fd7702  engine/app/konto.js
- fp:e395592abef262d360e4b229c32a855d703482c865047d349dcd054004fa5a01  engine/belege.py
- fp:9d104e6ca36ac4c24b5379c58f72723777dc1aefaa062269842c9df3bec4d58e  engine/hochladen_app.html
- fp:f4008627d37735b4ddc56904db390e9ac50d5f5dd66ffa909b82951d8fb3bd0c  engine/rueckmeldungen.py
- fp:5d5f33469c52694256b168e337856744fa1daf83dd4afc3fe4c9c59221d78cf0  engine/schreiben.py
- fp:394e155dd46fe3add3218e6f3ac4084feb5604fe37eb58b393452a3258da5a91  engine/sw.vorlage.js
- fp:e8c7d17242895b5f8004956e8b7f5c3cfa3a6e592f8283bd6bb7801cf3e1b261  engine/tests/test_zeitgrenze_776.py
- fp:9e2e9031ee58ca0f7e805be882f37a865a3acc8ead232ea896fa38a08614ff47  engine/vorlage.html

## Nachprüfung der Teständerung (2026-12-28, CI)

Anlass: In der CI brachen die Anfragen beim Start schon vor der Messung ab, weil die vorgestellte Uhr auch in echter Zeit weiterläuft.

Gegenprüfung (implementation-validator) der ersten Korrektur (Messung nach 8 s): VERIFIED mit Einschränkung, F001 (MEDIUM): eine um 1 bis 2 s zu kurze Grenze blieb unbemerkt.

Danach von der Hauptsitzung geschärft (nicht erneut vom Prüfer gesehen): Uhr angehalten, Messung bei 9,9 s und 10,1 s. Mutationsprobe: Grenze 10 s grün (4 passed), 9,8 s rot (4 failed), 10,3 s rot (4 failed). F001 behoben. App-Code unverändert.

Code reference: engine/tests/seiten_zeitgrenze.mjs, engine/tests/test_zeitgrenze_776.py

## Geprüfte Dateien

- sha256:7a55f446c2278d61f2149cde8e17b60ca1a94ee9238fa2299f1351226042609c  engine/app/konto.js
- sha256:c2c732f3d28c44a882835c9e901e48d80f3c617d9baa3ab8980ec7c842c14d50  engine/belege.py
- sha256:1c7e60bee9bed549760aebc3a40c1368b3e36587250f22cbfc95b19b8d1edebc  engine/hochladen_app.html
- sha256:0ca79a4e95d9f4f256875ee5f9e146874df37c2cddce6179b182d894e2694f1b  engine/rueckmeldungen.py
- sha256:adf17c48e2a5f3aa0949f254ee3b9e7cc9b7be0a64cfeb8dfced1334c661620b  engine/schreiben.py
- sha256:9635b0ac21cfddc106c43325a362161497dc308fe78500808eccf5bc952b4794  engine/sw.vorlage.js
- sha256:1dff27bd40c7a17ded3426e4297573adde3e46d8f92156d021d054c59a276709  engine/tests/test_zeitgrenze_776.py
- sha256:f5a35d354bd8b01ad4b79702490aeceec2be79aab94e56b899afba2c72c00625  engine/vorlage.html

## Prüfbasis

- base: 59d322e5001ae8588304920861d5dd8fec9ed76f
- blob:a17e12de689c470c2087de7c2096cb2c85925f0f  engine/app/konto.js
- blob:3d61203d58f8caae4552fc7d937388d496c5b2f3  engine/belege.py
- blob:009c26f007393489e0620456b9fc388cdd245596  engine/hochladen_app.html
- blob:2b5544e888d90c8ea28f6ee3b02668455fa10e3c  engine/rueckmeldungen.py
- blob:48688d42e7e89424d17c52a65266bedaa0df222e  engine/schreiben.py
- blob:94987cdc846f8cd1867aacbf90017cd789cdf492  engine/sw.vorlage.js
- blob:6f1768fe5e7060740f7efff012602b2cd73b7394  engine/tests/test_zeitgrenze_776.py
- blob:1c935a6297422a267aaaad69a965904ef99f7f97  engine/vorlage.html
- fp:b7feb9a5b4000e1d08e7db25fee9c9d42a53d8103c78bb06b1abfc2194fd7702  engine/app/konto.js
- fp:e395592abef262d360e4b229c32a855d703482c865047d349dcd054004fa5a01  engine/belege.py
- fp:9d104e6ca36ac4c24b5379c58f72723777dc1aefaa062269842c9df3bec4d58e  engine/hochladen_app.html
- fp:f4008627d37735b4ddc56904db390e9ac50d5f5dd66ffa909b82951d8fb3bd0c  engine/rueckmeldungen.py
- fp:5d5f33469c52694256b168e337856744fa1daf83dd4afc3fe4c9c59221d78cf0  engine/schreiben.py
- fp:394e155dd46fe3add3218e6f3ac4084feb5604fe37eb58b393452a3258da5a91  engine/sw.vorlage.js
- fp:c7ae8df5520e188de7197194c0252efb2ffe4209df212ecdbd2e54b49052b6ca  engine/tests/test_zeitgrenze_776.py
- fp:9e2e9031ee58ca0f7e805be882f37a865a3acc8ead232ea896fa38a08614ff47  engine/vorlage.html
