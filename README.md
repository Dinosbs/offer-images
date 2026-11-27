# Banner-Set-Generator

Browser-Tool, das den Photoshop-Workflow für Angebotsbilder ersetzt: Bilder und Logo hineinziehen, alle Formate werden automatisch erzeugt, bei Bedarf nachjustieren, mit einem Klick exportieren.

- **Eine Datei:** `banner-set-generator.html` per Doppelklick in Chrome oder Edge öffnen.
- **Kein Server, keine Installation, kein Internet nötig.** Bilder verlassen den Rechner nicht.

## Schnellstart

1. `banner-set-generator.html` öffnen.
2. Bilder (JPG, PNG, WebP) und Logo (SVG, PNG, WebP) in die Mitte ziehen.
3. Bei mehreren Bildern wählen: **Ein Set** (Bilder auf Formate verteilen) oder **Ein Set pro Bild**.
4. Kacheln prüfen, bei Bedarf anklicken und anpassen.
5. **Exportieren** → ZIP mit einem Ordner pro Set.

## Aktualisieren

Doppelklick auf **`update.bat`**. Die Datei

- holt mit Git (`git pull`) die neueste Version von `main`,
- lädt ohne Git die neueste Version als ZIP von GitHub und entpackt sie in den Ordner.

Formate und Einstellungen liegen im Browser (localStorage) und bleiben bei einem Update erhalten. Damit das ganze Team dieselben Formate nutzt, lassen sie sich unter **Formate → Exportieren (JSON)** teilen.

Erstmalig einrichten (mit Git):

```bash
git clone https://github.com/Dinosbs/offer-images.git
```

## Standardformate

| Nr | Name          | Verhältnis | Export-Auflösung | Logo |
|----|---------------|------------|------------------|------|
| 01 | T3            | 3:2        | 2700 × 1800      | nein |
| 02 | T2 Logo       | 3:2        | 2700 × 1800      | ja   |
| 03 | T1            | 3:1        | 4500 × 1500      | nein |
| 04 | T1 Logo       | 3:1        | 4500 × 1500      | ja   |
| 05 | Offer Details | 52:17      | 3900 × 1275      | nein |
| 06 | T4            | 2:1        | 3000 × 1500      | nein |
| 07 | Zusatzbild    | 52:17      | 3900 × 1275      | nein |

Unter **Formate** lassen sich Formate hinzufügen, bearbeiten, deaktivieren, löschen und umsortieren.

## Dateinamen

Standard: `{Set}_{Nr}_{Formatname}.{ext}`, z. B. `Set1_02_T2-Logo.jpg`. Leerzeichen werden zu Bindestrichen.

Weitere Platzhalter: `{Bild}`, `{Breite}`, `{Hoehe}`, `{Projekt}`, `{Datum}`.
