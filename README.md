# Banner-Set-Generator

Browser-Tool, das den Photoshop-Workflow für Angebotsbilder ersetzt: Bilder und Logo hineinziehen, alle Formate werden automatisch erzeugt, bei Bedarf nachjustieren, mit einem Klick exportieren.

- **Eine Datei:** `banner-set-generator.html` per Doppelklick in Chrome oder Edge öffnen.
- **Kein Server, keine Installation, kein Internet nötig.** Bilder verlassen den Rechner nur, wenn du sie über „Ins Backend“ bewusst hochlädst.
- **Ins Backend:** Die fertigen Bilder lassen sich direkt in die Offers auf admin.vorteile.net laden. Gesteuert wird alles im Browser, im Hintergrund läuft das Python-Skript `offer_bildtausch.py`.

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

1. **Quelle:** das aktuelle Banner-Set oder ein Ordner mit Dateien wie `01 T3.jpg`.
   - Bei mehreren Sets geht auch „Alle Sets nacheinander“, jedes mit eigenen Offer-IDs.
2. **Welche Bilder ersetzen:** Ein Häkchen je Backend-Feld. „Datei …“ wählt ein eigenes Bild, das Vorrang hat.
   - Feature T4 EN bekommt das T4-Bild, aber nur bei Offers, die dort schon ein Bild haben.
3. **Offer-IDs:** getrennt durch Komma, Leerzeichen oder Zeilen; ganze Backend-Links gehen auch. Die IDs werden mit dem Projekt beim jeweiligen Set gespeichert.
4. **Start**, **Stopp**, **Nur prüfen (Testlauf)** und **Chrome öffnen / Login prüfen** bzw. **Anmeldung prüfen**. Fortschritt, Protokoll und das Ergebnis je Offer erscheinen live im Fenster.

Welches Format in welches Feld kommt, steht unter **Formate** in der Spalte **Backend-Feld**:

| Format | Backend-Feld |
|---|---|
| 01 T3 | Feature T3 (Small) |
| 02 T2 Logo | Feature T2 (Medium) |
| 03 T1 | Feature T1 (Large) |
| 04 T1 Logo | Feature T1 with Logo (Large) |
| 05 Offer Details | Offer Details Page |
| 06 T4 | Feature T4 (Medium) und Feature T4 EN (Medium) |
| 07 Zusatzbild | wird nicht hochgeladen |

### Zwei Wege: über Chrome oder direkt über die API

Ganz oben im Fenster wählst du den **Weg ins Backend**. Das Ergebnis ist dasselbe.

| | Über Chrome (Voreinstellung) | Direkt über die API |
|---|---|---|
| Ablauf | eigenes Chrome-Fenster, bedient die Oberfläche | spricht direkt mit `api.vorteile.net`, schneller |
| Anmeldung | einmal im Chrome-Fenster | einmal im Fenster „Ins Backend“ |
| Braucht | Chrome und `playwright` | nur Python |
| Kontrolle | Bilder nach dem Neuladen | Bilder **und** alle anderen Felder des Offers |
| Alte Bilddateien | löscht die Oberfläche | bleiben erhalten |

**Der Weg über die API ist neu und wurde noch nicht am echten Backend erprobt.** Beim ersten Mal deshalb:
1. Anmelden, eine Test-ID eintragen, **Nur prüfen** anhaken, **Start**.
2. Dieselbe eine ID ohne Häkchen laufen lassen und das Offer im Backend ansehen.
3. Erst dann mehrere IDs.

So schützt der API-Weg die übrigen Angebotsdaten:
- Bilder werden zuerst hochgeladen, und ihre Größe wird kontrolliert. Erst danach wird das Offer geändert.
- Direkt vor dem Speichern liest er das Offer frisch. Hat gerade jemand anderes gespeichert, liest er neu und überschreibt nichts.
- Nach dem Speichern vergleicht er alle Felder. Hat sich außer den Bildern etwas geändert, **hält der ganze Lauf an** und nennt das Feld.
- Der Stand vor dem Speichern liegt als Datei in `%USERPROFILE%\.offer_bildtausch\sicherung`.

Das Passwort geht nur an den Dienst auf deinem Rechner. Mit „auf diesem PC merken“ wird es mit deinem Windows-Konto verschlüsselt in `%USERPROFILE%\.offer_bildtausch\zugang.dat` abgelegt; **Abmelden** löscht es.

**Wie es funktioniert:**
- Das Tool erzeugt die Bilder in Zielauflösung, mit JPEG/PNG und Qualität wie beim Export, und übergibt sie an `offer_bildtausch.py --server`.
- Das Skript läuft ohne Fenster im Hintergrund. Über Chrome öffnet es das Backend in einem eigenen Chrome-Fenster mit eigenem Profil; beim ersten Mal dort einmal einloggen. Dann lädt es die Bilder hoch, speichert und prüft nach dem Neuladen, ob die Bilder wirklich gewechselt haben.
- Die Schnittstelle ist nur auf dem eigenen Rechner erreichbar (`127.0.0.1:47815`). Webseiten aus dem Internet weist sie ab.
- Übergebene Bilder, Protokoll und Fehler-Screenshots liegen in `%USERPROFILE%\.offer_bildtausch`.
- Läuft der Dienst nicht, zeigt das Fenster einen Hinweis.
  - Nach dem ersten Start über `Banner-Tool starten.bat` kann der Browser den Dienst auch selbst starten, über den Knopf **Dienst starten**. Dafür meldet sich der Dienst unter Windows als Link `bsg-bildtausch:` an; abmelden mit `python offer_bildtausch.py --unregister`.
- Das Skript funktioniert weiterhin auch allein mit eigenem Fenster: `python offer_bildtausch.py`.

Voraussetzung: Python. Für den Weg über Chrome zusätzlich das Paket `playwright` (`pip install playwright`) und Google Chrome (sonst Microsoft Edge).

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
