# Banner-Set-Generator

Browser-Tool, das den Photoshop-Workflow für Angebotsbilder ersetzt: Bilder und Logo hineinziehen, alle Formate werden automatisch erzeugt, bei Bedarf nachjustieren, mit einem Klick exportieren.

- **Eine Datei:** `banner-set-generator.html` per Doppelklick in Chrome oder Edge öffnen.
- **Kein Server, keine Installation, kein Internet nötig.** Bilder verlassen den Rechner nur, wenn du sie über „Ins Backend“ bewusst hochlädst.
- **Ins Backend:** Die fertigen Bilder lassen sich direkt in die Offers auf admin.vorteile.net laden. Gesteuert wird alles im Browser, im Hintergrund läuft das Python-Skript `offer_bildtausch.py`. Es spricht direkt mit der API des Backends, ein Chrome-Fenster ist nicht mehr nötig.

## Schnellstart

1. **`Banner-Tool starten.bat`** doppelklicken. Das startet den Bildtausch-Dienst im Hintergrund und öffnet das Tool. Wer nur exportiert, kann auch einfach `banner-set-generator.html` öffnen.
2. Bilder (JPG, PNG, WebP) und Logo (SVG, PNG, WebP) in die Mitte ziehen.
3. Bei mehreren Bildern wählen:
   - **Bilder verteilen:** Die Bilder bilden ein Set und werden automatisch auf die Formate verteilt. Weitere Sets mit eigenen Bildern: siehe unten.
   - **Ein Set pro Bild:** Jedes Bild ergibt ein komplettes Set.

   Die Wahl lässt sich oben in der Leiste jederzeit ändern.
4. Kacheln prüfen. Ein Klick auf eine Kachel öffnet den Editor.
5. **Exportieren** → ZIP mit einem Ordner pro Set, oder **Ins Backend** → direkt in die Offers.

## Mehrere Sets mit eigenen Bildern

Im Modus **Bilder verteilen** hat jedes Set seinen eigenen Bilder-Pool. Die Automatik verteilt nur die Bilder dieses Sets auf seine Formate.

- **Neues Set** (unter den Sets oder links bei „Bilder“): Das Set wird angelegt und die Bildauswahl öffnet sich direkt.
- **Bilder zu einem Set:** „+ Bilder“ im Kopf des Sets, oder Dateien auf das Set ziehen. Beim Import über die Kopfleiste oder Ablegen ins Leere fragt das Tool, in welches Set (oder „Neues Set“).
- **Ein Bild in mehreren Sets:** In der linken Leiste das Bild auf ein anderes Set ziehen. Das × am Bild nimmt es aus diesem Set heraus; aus dem Projekt verschwindet es erst, wenn es in keinem Set mehr vorkommt.
- **Set löschen:** Papierkorb im Kopf des Sets. Bilder, die nur dort vorkommen, werden mit entfernt; Strg+Z macht es rückgängig.
- **Export:** Ein Ordner je Set. „Ins Backend“ kennt alle Sets mit ihren eigenen Offer-IDs; leere Sets werden übersprungen.

## Was die Automatik macht

- **Bildzuordnung:** Jedes Format und jedes Galerie-Feld bekommt automatisch das Bild, das am besten passt. Bewertet werden:
  - ob das Motiv im Ausschnitt bleibt, nichts zerschnitten wird und das Logo frei bleibt,
  - wie viel vom Bild durch das Seitenverhältnis verloren geht,
  - ob hochskaliert werden müsste.

  Die Passung steht in Prozent in der Auswahl unter jeder Kachel. Weitere Bilder kommen dorthin, wo sie fast genauso gut passen, bevorzugt in hintere Formate wie „Zusatzbild“; Bilder, die nirgends passen, werden nicht hineingezwungen (Hinweis über den Kacheln).
  - **Von Hand Gewähltes bleibt:** Was du per Auswahl oder Ziehen zuordnest oder zuschneidest, ist mit einem Schloss markiert und bleibt beim Hinzufügen weiterer Bilder unverändert. Ein Klick auf das Schloss gibt das Feld an die Automatik zurück.
  - **Neu verteilen:** „Automatisch zuordnen“ verteilt alles neu.
  - **Im Modus „Ein Set pro Bild“** gilt die Zuordnung für die zusätzlichen Galerie-Felder.

- **Bildausschnitt:** Das Bild füllt das Format. Der Ausschnitt folgt dem Motiv. Dafür werden Kontrast, Kanten, Hautton und, falls im Browser verfügbar, Gesichter ausgewertet.
  - Köpfe werden nicht abgeschnitten, und das Logo verdeckt das Motiv nicht.
  - Pro Bild lässt sich ein **Fokuspunkt** setzen: Doppelklick auf das Bild links oder „Fokuspunkt …“ im Editor.
- **Logo:** Steht oben links mit einheitlichem Abstand.
  - Querformat-Logos werden höchstens so groß wie Max. Breite × Max. Höhe.
  - Quadratische und hochformatige Logos werden höchstens 50 % davon.
  - Transparente Ränder im Logo werden ignoriert.
- **Lesbarkeit:** Ist der Hintergrund hinter dem Logo unruhig oder kontrastarm (unter 3 : 1), kommt automatisch ein Verlauf dahinter: schwarz bei hellem Logo, weiß bei dunklem Logo.
  - Standard ist eine **Ellipse mit Mittelpunkt in der linken oberen Ecke**. Unter Einstellungen lässt sich auf „Linear“ umstellen.
- Die Automatik überschreibt nur, was noch nicht von Hand geändert wurde. In der Ebenenliste ist das mit „Auto“ markiert. „Automatik neu anwenden“ setzt bewusst zurück.

Alle Grenzwerte stehen unter **Einstellungen**. Standardwerte:

| Einstellung | Standard |
|---|---|
| Logo-Abstand | 3 % der Formatbreite |
| Max. Breite (Querformat-Logo) | 25 % der Formatbreite |
| Max. Höhe | 25 % der Formathöhe |
| Mindestkontrast | 3 : 1 |
| Verlauf | Schwarz 60 % → transparent |

## Editor

| Aktion | Bedienung |
|---|---|
| Verschieben | Ziehen, Pfeiltasten 1 px, mit Shift 10 px |
| Skalieren | Anfasser ziehen; **Shift** = proportional, **Alt** = vom Mittelpunkt |
| Zuschneiden | **Doppelklick** auf Bild oder Logo (oder Enter): Bild im Rahmen verschieben und skalieren |
| Bild austauschen | Eigenschaften → „Austauschen“ oder Bild auf die Fläche ziehen; Position, Größe und Ausschnitt bleiben |
| Verlauf | Punkte direkt auf der Fläche ziehen, Farbe und Deckkraft je Punkt, Pipette; Ellipse (Standard, Mittelpunkt oben links) oder linear |
| Logo einfärben | Logo auswählen → **Farbüberlagerung**: Farbe (Weiß, Schwarz, Pipette, frei) und Deckkraft. Gilt je Logo und Format; „Auch für …“ übernimmt sie in die anderen Logo-Formate |
| Einrasten | Automatisch an Kanten, Mitten und anderen Ebenen (rote Hilfslinien, gleiche Abstände); **Strg** gedrückt halten schaltet es aus |
| Abstände messen | **Alt** gedrückt halten und über eine Ebene oder die Fläche fahren |
| Zoom | **Strg + Mausrad**, **Strg + 0** = einpassen, **Strg + 1** = 100 % |
| Ansicht verschieben | **Leertaste** + Ziehen oder Mausrad |
| Ebenen | Sichtbarkeit, Sperren, Reihenfolge per Drag & Drop, Deckkraft, **Strg + D** duplizieren, **Entf** löschen |
| Rückgängig | **Strg + Z** / **Strg + Shift + Z** |
| Format wechseln | **Bild ↑ / Bild ↓** |

**Logo-Verknüpfung:**
- **Verknüpft:** Änderungen an Logo und Logo-Verlauf (Position, Größe, Abstand) gehen an alle verknüpften Logo-Formate des Sets. Formate ohne Logo bleiben unberührt.
- **Umschalten:** je Format mit dem Knopf **„Logo verknüpft“ / „Logo eigenständig“** in der Leiste über der Arbeitsfläche, in den Logo-Eigenschaften oder in den Format-Eigenschaften. Ein eigenständiges Format behält seine Einstellungen; in der Formatliste links zeigt ein Kettensymbol den Zustand.
- **„Auf alle anwenden“** überträgt Logo und Verlauf des aktuellen Formats sofort auf alle Logo-Formate und verknüpft sie, bei mehreren Sets wahlweise auch über alle Sets.

Alle angezeigten Pixelwerte beziehen sich auf das exportierte Bild, unabhängig vom Zoom.

## Projekte

- **Projekt → Speichern** (Strg + S) legt eine `.banner.json` mit eingebetteten Bildern an. **Projekt → Öffnen** (Strg + O) oder die Datei hineinziehen öffnet sie wieder zum Weiterbearbeiten.
- Die letzte Sitzung wird zusätzlich automatisch im Browser gesichert und beim nächsten Start zum Wiederherstellen angeboten.

## Formate

**Formate** öffnet die Verwaltung. Dort lassen sich Formate hinzufügen, bearbeiten, deaktivieren, löschen und umsortieren.

**Galerie:** In der Spalte „Galerie“ lässt sich je Format „2 Bilder“ oder „3 Bilder“ wählen; Standard ist bei allen Formaten „Aus“.
- Das Format wird dann in gleich breite Felder nebeneinander geteilt.
- Jedes Feld bekommt ein eigenes Bild mit eigenem automatischem Ausschnitt.
- Zugeordnet wird per Auswahl unter der Kachel, im Editor oder indem man ein Bild auf das gewünschte Feld zieht. Ohne eigene Zuordnung kommen die nächsten Bilder der Reihe nach hinein.
- Abstand und Farbe der Fuge stehen unter Einstellungen (Standard 0,5 % der Formatbreite, weiß).

- Die Formate bleiben im Browser gespeichert.
- Über **Exportieren (JSON)** und **Importieren (JSON)** nutzt das ganze Team dieselben Vorlagen. Eine Format-JSON kann auch einfach ins Fenster gezogen werden.

| Nr | Name          | Verhältnis | Export-Auflösung | Logo |
|----|---------------|------------|------------------|------|
| 01 | T3            | 3:2        | 2700 × 1800      | nein |
| 02 | T2 Logo       | 3:2        | 2700 × 1800      | ja   |
| 03 | T1            | 3:1        | 4500 × 1500      | nein |
| 04 | T1 Logo       | 3:1        | 4500 × 1500      | ja   |
| 05 | Offer Details | 52:17      | 3900 × 1275      | nein |
| 06 | T4            | 2:1        | 3000 × 1500      | nein |
| 07 | Zusatzbild    | 52:17      | 3900 × 1275      | nein |

## Export

- PNG oder JPEG. Die JPEG-Qualität lässt sich per Schieberegler einstellen (Standard 85 %), die geschätzte Dateigröße wird angezeigt.
- Jede Datei hat exakt die Zielauflösung des Formats.
- Dateinamen-Schema: Standard ist `{Set}_{Nr}_{Formatname}.{ext}`, z. B. `Set1_02_T2-Logo.jpg`.
  - Weitere Platzhalter: `{Bild}`, `{Breite}`, `{Hoehe}`, `{Projekt}`, `{Datum}`.
- Umfang: ein einzelnes Format, ein Set als ZIP oder alles als ZIP mit einem Ordner pro Set.

## Ins Backend laden (Bildtausch)

Der Button **Ins Backend** neben „Exportieren“ öffnet ein Fenster mit denselben Einstellungen wie das Bildtausch-Skript:

1. **Anmeldung** (nur beim ersten Mal): E-Mail und Passwort wie bei admin.vorteile.net.
   - Die Daten gehen nur an den Bildtausch-Dienst auf dem eigenen PC. Er prüft die Anmeldung und speichert sie verschlüsselt mit dem Windows-Datenschutz (DPAPI) in `%USERPROFILE%\.offer_bildtausch\zugang.dat`. Nur der eigene Windows-Benutzer kann sie lesen; im Browser wird nichts gespeichert.
   - **Zugang ändern** (oben rechts im Fenster) hinterlegt ein neues Passwort, **Zugang löschen** entfernt die Daten wieder.
2. **Quelle:** das aktuelle Banner-Set oder ein Ordner mit Dateien wie `01 T3.jpg`.
   - Bei mehreren Sets geht auch „Alle Sets nacheinander“, jedes mit eigenen Offer-IDs.
3. **Welche Bilder ersetzen:** Ein Häkchen je Backend-Feld. „Datei …“ wählt ein eigenes Bild, das Vorrang hat.
   - Feature T4 EN bekommt das T4-Bild, aber nur bei Offers, die dort schon ein Bild haben.
4. **Offer-IDs:** getrennt durch Komma, Leerzeichen oder Zeilen; ganze Backend-Links gehen auch. Die IDs werden mit dem Projekt beim jeweiligen Set gespeichert.
5. **Start**, **Stopp**, **Nur prüfen (Testlauf)** und **Anmeldung prüfen**. Fortschritt, Protokoll und das Ergebnis je Offer erscheinen live im Fenster.

Welches Format in welches Feld kommt, steht unter **Formate** in der Spalte **Backend-Feld**:

| Format | Backend-Feld | Feld in der API |
|---|---|---|
| 01 T3 | Feature T3 (Small) | `imageFeatureSmallName` |
| 02 T2 Logo | Feature T2 (Medium) | `imageFeatureMediumName` |
| 03 T1 | Feature T1 (Large) | `imageFeatureLargeName` |
| 04 T1 Logo | Feature T1 with Logo (Large) | `imageFeatureT1Name` |
| 05 Offer Details | Offer Details Page | `imageOfferDetailsName` |
| 06 T4 | Feature T4 (Medium) und Feature T4 EN (Medium) | `imageFeatureT4Name`, `imageFeatureT4EnglishName` |
| 07 Zusatzbild | wird nicht hochgeladen | |

**Wie es funktioniert:**
- Das Tool erzeugt die Bilder in Zielauflösung, mit JPEG/PNG und Qualität wie beim Export, und übergibt sie an `offer_bildtausch.py --server`.
- Das Skript läuft ohne Fenster im Hintergrund und arbeitet die Offers nacheinander über die API ab (`api.vorteile.net`):
  1. Offer frisch lesen und prüfen, ob alle gewählten Bildfelder vorhanden sind.
  2. Bilder hochladen, je Bild und Feld nur einmal pro Lauf.
  3. Den bisherigen Stand des Offers als JSON sichern (`%USERPROFILE%\.offer_bildtausch\sicherung`).
  4. Speichern: Nur die Bildfelder ändern sich, alles andere wird unverändert zurückgeschickt.
  5. Neu lesen und kontrollieren: Die Bildfelder müssen die neuen Bilder zeigen, alle anderen Felder müssen gleich geblieben sein. Hat sich etwas anderes geändert, **hält der Lauf an**, damit man es im Backend prüfen kann.
- Der **Testlauf** liest jedes Offer, zeigt das aktuelle Bild je Feld und lässt den Server prüfen, ob er das Speichern annehmen würde. Hochgeladen oder gespeichert wird dabei nichts.
- Alte Bilddateien bleiben auf dem Server liegen, weil andere Offers (z. B. Kopien) dieselbe Datei nutzen können.
- Die Schnittstelle ist nur auf dem eigenen Rechner erreichbar (`127.0.0.1:47815`). Webseiten aus dem Internet weist sie ab.
- Übergebene Bilder, Protokoll und Sicherungen liegen in `%USERPROFILE%\.offer_bildtausch`. Passwort und Token stehen nie im Protokoll.
- Läuft der Dienst nicht, zeigt das Fenster einen Hinweis.
  - Nach dem ersten Start über `Banner-Tool starten.bat` kann der Browser den Dienst auch selbst starten, über den Knopf **Dienst starten**. Dafür meldet sich der Dienst unter Windows als Link `bsg-bildtausch:` an; abmelden mit `python offer_bildtausch.py --unregister`.
  - Läuft noch die alte Version mit Chrome, meldet das Fenster das. Ein neuer Start ersetzt sie automatisch.
- Das Skript funktioniert weiterhin auch allein mit eigenem Fenster: `python offer_bildtausch.py`. Die Zugangsdaten lassen sich dort über **Zugangsdaten …** eingeben oder in der Konsole mit `python offer_bildtausch.py --zugang`.

**Erster Einsatz:** Zuerst einen **Testlauf** mit den gewünschten Offer-IDs machen und im Protokoll prüfen, ob „aktuell …“ je Feld die erwarteten Dateinamen zeigt (z. B. bei „Feature T1 with Logo“ ein T1-Logo-Bild). Danach den ersten echten Lauf mit **einem** Offer machen und das Ergebnis im Backend ansehen.

Voraussetzung: Python 3.8 oder neuer, ohne Zusatzpakete. Chrome und `playwright` werden nicht mehr gebraucht; der alte Ordner `%USERPROFILE%\.offer_bildtausch\browser-profil` kann gelöscht werden.

## Aktualisieren

Doppelklick auf **`update.bat`**:

- **Mit Git:** holt die neueste Version von `main` (`git pull`).
- **Ohne Git:** lädt die neueste Version als ZIP von GitHub und entpackt sie in den Ordner.
- **Dienst:** Ein laufender Bildtausch-Dienst wird vorher beendet, damit danach die neue Version startet.

Formate, Einstellungen und die Sitzungssicherung liegen im Browser und bleiben bei einem Update erhalten.

Erstmalig einrichten (mit Git):

```bash
git clone https://github.com/Dinosbs/offer-images.git
```

## Technik

- HTML, CSS und JavaScript stehen inline in einer Datei, ohne externe Bibliotheken. Den ZIP-Export erzeugt das Tool selbst.
- Alle Geometrien werden in Exportpixeln gespeichert. Die Vorschau nutzt verkleinerte Bildstufen, der Export rendert aus dem Original in Zielauflösung.
- Zielbrowser: aktuelles Chrome und Edge.
