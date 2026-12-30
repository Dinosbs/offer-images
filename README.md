# Banner-Set-Generator

Browser-Tool, das den Photoshop-Workflow für Angebotsbilder ersetzt: Bilder und Logo hineinziehen, alle Formate werden automatisch erzeugt, bei Bedarf nachjustieren, dann herunterladen oder direkt ins Backend laden.

- **Eine Datei:** `banner-set-generator.html` per Doppelklick in Chrome oder Edge öffnen.
- **Kein Server, keine Installation, kein Internet nötig.** Bilder verlassen den Rechner nur, wenn du sie bewusst ins Backend hochlädst.
- **Ins Backend:** Die fertigen Bilder lassen sich direkt in die Offers auf admin.vorteile.net laden. Gesteuert wird alles im Browser, im Hintergrund läuft das Python-Skript `offer_bildtausch.py`.

## Schnellstart

**`Banner-Tool starten.bat`** doppelklicken. Das startet den Bildtausch-Dienst im Hintergrund und öffnet das Tool. Wer nur herunterlädt, kann auch einfach `banner-set-generator.html` öffnen.

Oben stehen drei Schritte. Du kannst jederzeit hin und her wechseln, nichts geht verloren.

| Schritt | Was du dort machst |
|---|---|
| **1 Bilder** | Bilder (JPG, PNG, WebP) und Logo (SVG, PNG, WebP) hineinziehen, Sets anlegen |
| **2 Anpassen** | Alle Formate ansehen, andere Bilder wählen, per Klick im Editor nachjustieren |
| **3 Fertigstellen** | Als ZIP herunterladen oder ins Backend laden |

Alles Seltene (Projekt öffnen und speichern, Formate, Einstellungen, Tastenkürzel) steht im **Menü** oben links.

## Schritt 1: Bilder und Sets

Bei mehreren Bildern stehen über den Bildern zwei Möglichkeiten zur Wahl:

- **Bilder auf die Formate verteilen** (Standard): Jedes Format bekommt das Bild, das am besten passt.
- **Aus jedem Bild ein eigenes Set:** Jedes Bild ergibt alle Formate.

**Mehrere Sets mit eigenen Bildern**, z. B. für mehrere Angebote:

- **Weiteres Set mit anderen Bildern** legt ein Set an und öffnet direkt die Bildauswahl.
- **Bilder zu einem Set:** „Hinzufügen“ in der Karte des Sets, oder Dateien auf die Karte ziehen. Beim Ablegen daneben fragt das Tool, in welches Set.
- **Ein Bild in mehreren Sets:** Das Bild auf die Karte des anderen Sets ziehen. Das × am Bild nimmt es nur aus diesem Set heraus.
- **Umbenennen:** auf den Namen klicken. So heißen auch der Ordner und die Dateien beim Herunterladen.
- **Löschen:** Papierkorb in der Karte. Strg+Z macht es rückgängig.

**Fokuspunkt:** Mit der Maus auf ein Bild gehen und auf das Zielkreuz klicken (oder Doppelklick). Der Punkt legt fest, was in allen Formaten sichtbar bleibt.

## Schritt 2: Anpassen

- **Anderes Bild:** Unter jedem Format steht das verwendete Bild. Ein Klick darauf zeigt alle Bilder mit der Passung in Prozent; auch „Automatisch wählen“ und ein anderes Bild vom Rechner gehen dort.
- **Bearbeiten:** Ein Klick auf die Vorschau öffnet den Editor.
- **Hinweise** oben rechts listet alles auf, was man sich ansehen sollte, etwa zu kleine Bilder oder ein fehlendes Logo. Ein Klick führt an die Stelle.
- **Aktionen** neben dem Set: Bilder neu verteilen, der Reihe nach verteilen oder alles auf Automatik zurücksetzen.
- **⋯** an jedem Format: einzeln herunterladen oder auf Automatik zurücksetzen.
- Bei mehreren Sets steht links eine Liste zum Springen.

## Was die Automatik macht

- **Bildzuordnung:** Jedes Format und jedes Galerie-Feld bekommt automatisch das Bild, das am besten passt. Bewertet werden:
  - ob das Motiv im Ausschnitt bleibt, nichts zerschnitten wird und das Logo frei bleibt,
  - wie viel vom Bild durch das Seitenverhältnis verloren geht,
  - ob hochskaliert werden müsste.

  Weitere Bilder kommen dorthin, wo sie fast genauso gut passen, bevorzugt in hintere Formate wie „Zusatzbild“. Bilder, die nirgends passen, werden nicht hineingezwungen und stehen über den Formaten. Von dort lassen sie sich auf ein Format ziehen.
  - **Von Hand Gewähltes bleibt**, auch wenn weitere Bilder dazukommen. „Automatisch wählen“ gibt das Format an die Automatik zurück.
  - **Bei „Aus jedem Bild ein eigenes Set“** gilt die Zuordnung für die zusätzlichen Galerie-Felder.

- **Bildausschnitt:** Das Bild füllt das Format. Der Ausschnitt folgt dem Motiv. Dafür werden Kontrast, Kanten, Hautton und, falls im Browser verfügbar, Gesichter ausgewertet.
  - Köpfe werden nicht abgeschnitten, und das Logo verdeckt das Motiv nicht.
  - Mit einem **Fokuspunkt** legst du selbst fest, was sichtbar bleibt (Schritt 1 oder im Editor).
- **Logo:** Steht oben links mit einheitlichem Abstand.
  - Querformat-Logos werden höchstens so groß wie größte Breite × größte Höhe.
  - Quadratische und hochformatige Logos werden höchstens 50 % davon.
  - Transparente Ränder im Logo werden ignoriert.
- **Lesbarkeit:** Ist der Hintergrund hinter dem Logo unruhig oder kontrastarm (unter 3 : 1), kommt automatisch ein Verlauf dahinter: schwarz bei hellem Logo, weiß bei dunklem Logo.
  - Standard ist eine **Ellipse mit Mittelpunkt in der linken oberen Ecke**. In den Einstellungen lässt sich auf „Linear“ umstellen.
- Die Automatik überschreibt nur, was noch nicht von Hand geändert wurde. Im Editor steht bei jeder Ebene „Automatisch platziert“ oder „Von Hand angepasst“; „Zurück zur Automatik“ setzt sie zurück.

Alle Grenzwerte stehen im **Menü → Einstellungen**. Standardwerte:

| Einstellung | Standard |
|---|---|
| Logo-Abstand | 3 % der Formatbreite |
| Größte Breite (Querformat-Logo) | 25 % der Formatbreite |
| Größte Höhe | 25 % der Formathöhe |
| Mindestkontrast | 3 : 1 |
| Verlauf | Schwarz 60 % → transparent |

## Editor

| Aktion | Bedienung |
|---|---|
| Verschieben | Ziehen, Pfeiltasten 1 px, mit Shift 10 px |
| Skalieren | Anfasser ziehen; **Shift** = proportional, **Alt** = vom Mittelpunkt |
| Zuschneiden | **Doppelklick** auf Bild oder Logo (oder Enter): Bild im Rahmen verschieben und skalieren |
| Bild austauschen | rechts auf das Bild klicken („Wechseln“) oder eine Datei auf die Fläche ziehen; Position, Größe und Ausschnitt bleiben |
| Ausrichten | rechts unter „Anordnung“: links, mittig, rechts, oben, unten am Format |
| Verlauf | Punkte direkt auf der Fläche ziehen, Farbe und Deckkraft je Punkt, Pipette; Ellipse (Standard, Mittelpunkt oben links) oder linear |
| Logo einfärben | Logo auswählen → Schalter **Logo einfärben**: Farbe (Weiß, Schwarz, Pipette, frei) und Deckkraft. Gilt nur für dieses Format; „Auch für …“ übernimmt sie in die anderen |
| Einrasten | Automatisch an Kanten, Mitten und anderen Ebenen (rote Hilfslinien, gleiche Abstände); **Strg** gedrückt halten schaltet es aus |
| Abstände messen | **Alt** gedrückt halten und über eine Ebene oder die Fläche fahren |
| Zoom | **Strg + Mausrad**, **Strg + 0** = einpassen, **Strg + 1** = 100 % |
| Ansicht verschieben | **Leertaste** + Ziehen oder Mausrad |
| Ebenen | Sichtbarkeit, Sperren, Reihenfolge per Drag & Drop, Deckkraft, **Strg + D** duplizieren, **Entf** löschen |
| Rückgängig | **Strg + Z** / **Strg + Shift + Z** |
| Format wechseln | links anklicken oder **Bild ↑ / Bild ↓** |

**Logo-Verknüpfung:** Logo auswählen, dann rechts der Schalter **„Mit anderen Formaten verknüpft“**.
- **An** (Standard): Änderungen an Logo und Logo-Verlauf (Position, Größe, Abstand) gelten auch für die anderen verknüpften Formate des Sets.
- **Aus:** Änderungen gelten nur für dieses Format. In der Formatliste links zeigt ein Kettensymbol den Zustand.
- **„Auf alle anwenden“** überträgt Logo und Verlauf dieses Formats sofort auf alle Formate mit Logo und verknüpft sie, bei mehreren Sets wahlweise in allen Sets.

Alle angezeigten Pixelwerte beziehen sich auf das exportierte Bild, unabhängig vom Zoom.

## Projekte

- **Menü → Projekt speichern** (Strg + S) legt eine `.banner.json` mit eingebetteten Bildern an. **Menü → Projekt öffnen** (Strg + O) oder die Datei hineinziehen öffnet sie wieder zum Weiterbearbeiten.
- Die letzte Sitzung wird zusätzlich automatisch im Browser gesichert und beim nächsten Start zum Wiederherstellen angeboten.

## Formate

**Menü → Formate** (oder „Bearbeiten“ bei den Formaten in Schritt 1). Dort lassen sich Formate hinzufügen, bearbeiten, ausschalten, löschen und umsortieren.

**Galerie:** In der Spalte „Bilder“ steht, wie viele Bilder nebeneinander liegen: 1, 2 oder 3. Standard ist 1.
- Das Format wird in gleich breite Felder geteilt, jedes Feld bekommt ein eigenes Bild mit eigenem Ausschnitt.
- In Schritt 2 hat jedes Feld seine eigene Bildauswahl.
- Abstand und Farbe der Fuge stehen in den Einstellungen unter „Galerie“ (Standard 0,5 % der Formatbreite, weiß).

Die Formate bleiben im Browser gespeichert. Mit **In Datei speichern** und **Aus Datei laden** nutzt das ganze Team dieselben. Eine Formatdatei kann auch einfach ins Fenster gezogen werden.

| Nr | Name          | Verhältnis | Export-Auflösung | Logo |
|----|---------------|------------|------------------|------|
| 01 | T3            | 3:2        | 2700 × 1800      | nein |
| 02 | T2 Logo       | 3:2        | 2700 × 1800      | ja   |
| 03 | T1            | 3:1        | 4500 × 1500      | nein |
| 04 | T1 Logo       | 3:1        | 4500 × 1500      | ja   |
| 05 | Offer Details | 52:17      | 3900 × 1275      | nein |
| 06 | T4            | 2:1        | 3000 × 1500      | nein |
| 07 | Zusatzbild    | 52:17      | 3900 × 1275      | nein |

## Schritt 3: Herunterladen

- JPEG oder PNG. Die JPEG-Qualität lässt sich einstellen (Standard 85 %), die geschätzte Größe steht rechts.
- Jede Datei hat exakt die Zielauflösung des Formats.
- Bei mehreren Sets lässt sich auswählen, welche in die ZIP kommen. Jedes Set bekommt einen eigenen Ordner; ein einzeln gewähltes Set kommt ohne Ordner.
- Dateinamen: Standard ist `{Set}_{Nr}_{Formatname}.{ext}`, z. B. `Set1_02_T2-Logo.jpg`. Über „Ändern“ gehen auch `{Bild}`, `{Breite}`, `{Hoehe}`, `{Projekt}` und `{Datum}`.
- Ein einzelnes Format lädst du in Schritt 2 über ⋯ herunter.

## Schritt 3: Ins Backend laden (Bildtausch)

1. **In welche Offers?** Offer-IDs mit Komma, Leerzeichen oder Zeilenumbruch trennen; ganze Backend-Links gehen auch. Bei mehreren Sets hat jedes seine eigene Zeile, Sets ohne ID oder ohne Häkchen werden übersprungen. Die IDs werden im Projekt gespeichert.
2. **Welche Bilder ersetzen?** Ein Häkchen je Bildfeld. „Eigene Datei …“ nimmt stattdessen ein anderes Bild.
   - Feature T4 EN bekommt das T4-Bild, aber nur bei Offers, die dort schon ein Bild haben.
   - **Aus einem Ordner** lädt fertige Dateien wie `01 T3.jpg`, auch ganz ohne Projekt.
3. **Erst nur prüfen** liest die Offers und meldet Probleme, ohne etwas zu ändern.
4. **Hochladen** zeigt vor dem Start noch einmal, was wohin kommt. Während des Laufs steht dort **Anhalten**. Ergebnis je Offer und Protokoll erscheinen auf der Seite. Du kannst währenddessen weiterarbeiten, der Fortschritt steht oben rechts.

Welches Format in welches Feld kommt, steht unter **Menü → Formate** in der Spalte **Feld im Backend**:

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

Den Weg wählst du ganz oben auf der Seite neben „Verbunden“. Das Ergebnis ist dasselbe.

| | Über Chrome (Voreinstellung) | Direkt (API) |
|---|---|---|
| Ablauf | eigenes Chrome-Fenster, bedient die Oberfläche | spricht direkt mit `api.vorteile.net`, schneller |
| Anmeldung | einmal im Chrome-Fenster | einmal auf der Seite |
| Braucht | Chrome und `playwright` | nur Python |
| Kontrolle | Bilder nach dem Neuladen | Bilder **und** alle anderen Felder des Offers |
| Alte Bilddateien | löscht die Oberfläche | bleiben erhalten |

**Der Weg über die API ist neu und wurde noch nicht am echten Backend erprobt.** Beim ersten Mal deshalb:
1. Anmelden, eine Test-ID eintragen, **Erst nur prüfen**.
2. Dieselbe eine ID mit **Hochladen** laufen lassen und das Offer im Backend ansehen.
3. Erst dann mehrere IDs.

So schützt der API-Weg die übrigen Angebotsdaten:
- Bilder werden zuerst hochgeladen, und ihre Größe wird kontrolliert. Erst danach wird das Offer geändert.
  - Der Server verkleinert große Bilder beim Upload, z. B. 2700 × 1800 auf 2160 × 1440. Das ist in Ordnung und steht im Protokoll. Verzerrte, beschnittene oder viel zu kleine Bilder brechen den Vorgang ab, bevor am Offer etwas geändert wird.
- Direkt vor dem Speichern liest er das Offer frisch. Hat gerade jemand anderes gespeichert, liest er neu und überschreibt nichts.
- Nach dem Speichern vergleicht er alle Felder. Hat sich außer den Bildern etwas geändert, **hält der ganze Lauf an** und nennt das Feld.
- Der Stand vor dem Speichern liegt als Datei in `%USERPROFILE%\.offer_bildtausch\sicherung`.

Das Passwort geht nur an den Dienst auf deinem Rechner. Mit „auf diesem PC merken“ wird es mit deinem Windows-Konto verschlüsselt in `%USERPROFILE%\.offer_bildtausch\zugang.dat` abgelegt; **Abmelden** löscht es.

**Wie es funktioniert:**
- Das Tool erzeugt die Bilder in Zielauflösung, mit Dateityp und Qualität wie unter „Herunterladen“ eingestellt, und übergibt sie an `offer_bildtausch.py --server`.
- Das Skript läuft ohne Fenster im Hintergrund. Über Chrome öffnet es das Backend in einem eigenen Chrome-Fenster mit eigenem Profil; beim ersten Mal dort einmal einloggen. Dann lädt es die Bilder hoch, speichert und prüft nach dem Neuladen, ob die Bilder wirklich gewechselt haben.
- Die Schnittstelle ist nur auf dem eigenen Rechner erreichbar (`127.0.0.1:47815`). Webseiten aus dem Internet weist sie ab.
- Übergebene Bilder, Protokoll und Fehler-Screenshots liegen in `%USERPROFILE%\.offer_bildtausch`.
- Läuft der Dienst nicht, zeigt die Seite einen Hinweis.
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

- HTML, CSS und JavaScript stehen inline in einer Datei, ohne externe Bibliotheken. Die ZIP-Datei erzeugt das Tool selbst.
- Alle Geometrien werden in Pixeln des fertigen Bildes gespeichert. Die Vorschau nutzt verkleinerte Bildstufen, das fertige Bild entsteht aus dem Original in Zielauflösung.
- Zielbrowser: aktuelles Chrome und Edge.
