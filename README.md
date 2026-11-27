# Banner-Set-Generator

Browser-Tool, das den Photoshop-Workflow für Angebotsbilder ersetzt: Bilder und Logo hineinziehen, alle Formate werden automatisch erzeugt, bei Bedarf nachjustieren, mit einem Klick exportieren.

- **Eine Datei:** `banner-set-generator.html` per Doppelklick in Chrome oder Edge öffnen.
- **Kein Server, keine Installation, kein Internet nötig.** Bilder verlassen den Rechner nicht.

## Schnellstart

1. `banner-set-generator.html` öffnen.
2. Bilder (JPG, PNG, WebP) und Logo (SVG, PNG, WebP) in die Mitte ziehen.
3. Bei mehreren Bildern wählen:
   - **Ein Set:** Die Bilder werden auf die Formate verteilt (Auswahl unter jeder Kachel oder Bild auf die Kachel ziehen).
   - **Ein Set pro Bild:** Jedes Bild ergibt ein komplettes Set.

   Die Wahl lässt sich oben in der Leiste jederzeit ändern.
4. Kacheln prüfen. Ein Klick auf eine Kachel öffnet den Editor.
5. **Exportieren** → ZIP mit einem Ordner pro Set.

## Was die Automatik macht

- **Bildausschnitt:** Das Bild füllt das Format. Der Ausschnitt folgt dem Motiv. Dafür werden Kontrast, Kanten, Hautton und, falls im Browser verfügbar, Gesichter ausgewertet.
  - Köpfe werden nicht abgeschnitten, und das Logo verdeckt das Motiv nicht.
  - Pro Bild lässt sich ein **Fokuspunkt** setzen: Doppelklick auf das Bild links oder „Fokuspunkt …“ im Editor.
- **Logo:** Steht oben links mit einheitlichem Abstand.
  - Querformat-Logos werden höchstens so groß wie Max. Breite × Max. Höhe.
  - Quadratische und hochformatige Logos werden höchstens 50 % davon.
  - Transparente Ränder im Logo werden ignoriert.
- **Lesbarkeit:** Ist der Hintergrund hinter dem Logo unruhig oder kontrastarm (unter 3 : 1), kommt automatisch ein Verlauf dahinter: schwarz bei hellem Logo, weiß bei dunklem Logo.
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
| Verlauf | Punkte direkt auf der Fläche ziehen, Farbe und Deckkraft je Punkt, Pipette, linear oder radial |
| Einrasten | Automatisch an Kanten, Mitten und anderen Ebenen (rote Hilfslinien, gleiche Abstände); **Strg** gedrückt halten schaltet es aus |
| Abstände messen | **Alt** gedrückt halten und über eine Ebene oder die Fläche fahren |
| Zoom | **Strg + Mausrad**, **Strg + 0** = einpassen, **Strg + 1** = 100 % |
| Ansicht verschieben | **Leertaste** + Ziehen oder Mausrad |
| Ebenen | Sichtbarkeit, Sperren, Reihenfolge per Drag & Drop, Deckkraft, **Strg + D** duplizieren, **Entf** löschen |
| Rückgängig | **Strg + Z** / **Strg + Shift + Z** |
| Format wechseln | **Bild ↑ / Bild ↓** |

Der Schalter **„Auf alle Logo-Formate übertragen“** übernimmt Änderungen an Logo und Logo-Verlauf in alle Logo-Formate des Sets. Formate ohne Logo bleiben unberührt.

Alle angezeigten Pixelwerte beziehen sich auf das exportierte Bild, unabhängig vom Zoom.

## Projekte

- **Projekt → Speichern** (Strg + S) legt eine `.banner.json` mit eingebetteten Bildern an. **Projekt → Öffnen** (Strg + O) oder die Datei hineinziehen öffnet sie wieder zum Weiterbearbeiten.
- Die letzte Sitzung wird zusätzlich automatisch im Browser gesichert und beim nächsten Start zum Wiederherstellen angeboten.

## Formate

**Formate** öffnet die Verwaltung. Dort lassen sich Formate hinzufügen, bearbeiten, deaktivieren, löschen und umsortieren.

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

## Aktualisieren

Doppelklick auf **`update.bat`**:

- **Mit Git:** holt die neueste Version von `main` (`git pull`).
- **Ohne Git:** lädt die neueste Version als ZIP von GitHub und entpackt sie in den Ordner.

Formate, Einstellungen und die Sitzungssicherung liegen im Browser und bleiben bei einem Update erhalten.

Erstmalig einrichten (mit Git):

```bash
git clone https://github.com/Dinosbs/offer-images.git
```

## Technik

- HTML, CSS und JavaScript stehen inline in einer Datei, ohne externe Bibliotheken. Den ZIP-Export erzeugt das Tool selbst.
- Alle Geometrien werden in Exportpixeln gespeichert. Die Vorschau nutzt verkleinerte Bildstufen, der Export rendert aus dem Original in Zielauflösung.
- Zielbrowser: aktuelles Chrome und Edge.
