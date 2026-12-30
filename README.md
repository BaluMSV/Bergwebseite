# Bahnberge.de

Statische Website für Wanderungen mit der Bahn ab München. Die Seiten liegen
als HTML-, CSS- und JavaScript-Dateien im Projektstamm.
Das mehrgrößige `favicon.ico` im Projektstamm wird von Browsern automatisch
als Website-Symbol verwendet.

## Inhalte pflegen

Jede Angabe steht nur an einer Stelle. Nach jeder Änderung genügt ein Befehl:

```sh
python scripts/build.py
```

Mit `python scripts/build.py --check` lässt sich prüfen, ob alles aktuell ist.
Die Tests laufen mit `python -m unittest discover -s scripts`. Der
IONOS-Workflow führt den Build vor jedem Upload aus. Bei fehlenden oder
unbekannten Angaben, etwa einem falsch geschriebenen Bahnhof, bricht er mit
einer Fehlermeldung ab und lädt nichts hoch.

| Was | Wo |
| --- | --- |
| Gipfel: Name, Höhe, Tour, Bahnhof, Wanderregion, Tourenlink usw. | `data/summits.js` |
| Bahnhöfe inklusive DB-Angaben für die Planung | `data/Zielbahnhöfe.js` |
| Wanderregionen, Kartenflächen, Fahrzeiten | `data/mountainRegions.js` |
| Regionstexte (`page`: Regionsseite, `overview`: Übersicht) | `data/regionDescriptions.json` |
| Bahnlinien und Wanderungen | `data/Bahnlinien.js`, `data/hikes.js` |

Der Build erzeugt daraus:

- **Gipfelseiten** vollständig. Für einen neuen Gipfel reicht ein Eintrag in
  `data/summits.js`; die Seite, Links, Planung und Sitemap entstehen
  automatisch. Änderungen direkt an diesen HTML-Dateien werden überschrieben.
  Die Angaben „Zielbahnhof“ und „Wanderregion“ unter „Auf einen Blick“ verlinken
  auf die jeweilige Seite; Bahnhöfe ohne eigene Seite bleiben Text. Unten
  verlinkt jede Gipfelseite drei weitere Ziele: zuerst vom selben Bahnhof,
  dann die nächstgelegenen nach `coordinates`.
- die Gipfellisten der **Regionsseiten** und die Linklisten der
  **Bahnhofsseiten** (Blöcke zwischen `region-content`- bzw.
  `internal-links`-Markierungen)
- die Übersichten `wanderregionen.html` und `bahnlinien.html`
- den **Linkblock** unter dem Textblock der Startseite: alle Wanderregionen und
  die Gipfel mit `featured: true` in `data/summits.js`
- den **Seitenpfad** (Brotkrumen) auf Gipfel-, Regions- und Bahnhofsseiten
  sowie die strukturierten Daten dazu und für den Seitennamen
- Titel, Beschreibung und Canonical sowie `sitemap.xml`
- **Vorschaudaten** (Open Graph) für geteilte Links, aus Titel und
  Beschreibung jeder Seite, derzeit ohne Bild

Die Sitemap enthält je Seite das Datum der letzten Inhaltsänderung. Den Stand
dafür speichert der Build in `scripts/lastmod.json`; diese Datei mit
einchecken und nicht von Hand ändern. Links auf `index.html` stellt der Build
auf `./` um, damit keine Weiterleitung entsteht.

Neue Regions- oder Bahnhofsseiten werden als HTML-Datei angelegt (eine
bestehende als Vorlage kopieren); der Build ergänzt ihre Listen und Metadaten.
Die übrigen Seiten brauchen eine eigene `<meta name="description">`.

Unfertige Seiten und Hilfsseiten tragen
`<meta name="robots" content="noindex">` und fehlen dadurch in der Sitemap.
Sobald eine Seite fertig ist, diese Zeile entfernen und den Build ausführen.

Die Weglänge und die Höhenmeter stehen gemeinsam im Feld `distance`, zum
Beispiel `"ca. 7 km · 850 hm im Aufstieg"`. Nicht bekannte Höhenmeter sind als
„nicht angegeben“ gekennzeichnet; dieser Zusatz erscheint nicht auf den
Gipfelseiten. Die Reihenfolge in `data/summits.js`
bestimmt die „Tour der Woche“.

## Leaflet-Karten

Leaflet 1.9.4 wird lokal aus `vendor/leaflet/dist/` geladen. Die Website nutzt
weiterhin Kartenkacheln von OpenStreetMap; beim Anzeigen der Karte stellt der
Browser deshalb weiterhin eine Verbindung zu deren Kachelservern her. Die
OpenStreetMap-Attribution wird auf den Karten angezeigt.

## Sprachen

Deutsch ist die führende Sprache. Die deutschen Texte in den HTML-Seiten und in
`data/` bleiben die inhaltliche Quelle; die lokal gepflegten Übersetzungen für Englisch und
Spanisch stehen zentral in `language.js` im Objekt `translations`. Es wird
kein Übersetzungsdienst eingebunden und kein Seitentext zu einem solchen
Dienst übertragen.

Wenn ein deutscher Text ergänzt oder geändert wird, kann der exakte sichtbare
Text als Schlüssel in `translations` eingetragen werden. Für jeden Schlüssel
können `en` und `es` ergänzt werden. Noch nicht eingetragene Texte bleiben in
der gewählten Sprache deutsch. Die Übersetzungslogik berücksichtigt auch
dynamisch erzeugte Texte; für variable Textteile gibt es die Regeln in
`dynamicTranslations`. Die Auswahl wird lokal im Browser gespeichert.

## GitHub Pages

Der Workflow `.github/workflows/pages.yml` wird manuell gestartet. Für die
Veröffentlichung unter `BaluMSV/Bergwebseite`:

1. Ein öffentliches Repository namens `Bergwebseite` auf GitHub anlegen.
2. Den Projektinhalt in dieses Repository pushen.
3. Unter **Settings > Pages** als Build- und Deploymentquelle **GitHub Actions**
   auswählen.
4. Unter **Actions** den Workflow **Deploy to GitHub Pages** manuell starten.

Nach erfolgreichem Deployment ist die Website unter
`https://balumsv.github.io/Bergwebseite/` erreichbar. Das Repository und sein
Quellcode sind bei dieser öffentlichen Einstellung ebenfalls öffentlich.
Auch bei einem privaten Repository ist der Browser-Code einer veröffentlichten
Website für Besucher einsehbar: HTML, CSS, JavaScript und ausgelieferte Dateien
werden an deren Browser gesendet. Ein privates Repository schützt den
Repository-Zugriff, nicht den Code, der für eine öffentliche Website benötigt
wird.

## Automatischer Upload zu IONOS

Der Workflow `.github/workflows/deploy-ionos.yml` lädt die Dateien bei jedem
Push auf `main` zusätzlich per SFTP auf den IONOS-Webspace. Lege dafür unter
**Settings > Secrets and variables > Actions** folgende Repository-Secrets an:

- `SFTP_HOST`: Servername aus den IONOS-SFTP-Zugangsdaten
- `SFTP_PORT`: SFTP-Port, üblicherweise `22`
- `SFTP_USERNAME`: SFTP-Benutzername
- `SFTP_PASSWORD`: SFTP-Passwort
- `SFTP_KNOWN_HOSTS`: geprüfter SSH-Hostkey des SFTP-Servers im OpenSSH-Format
- `SFTP_TARGET_DIR`: Ordner im Webspace, der als Dokumentenstamm für die Domain
  konfiguriert ist. Falls er noch nicht existiert, erstellt der Workflow ihn;
  sein übergeordneter Ordner muss bereits vorhanden sein.

Den Hostkey erhältst du von IONOS oder mit `ssh-keyscan -p <Port> <Host>`.
Vergleiche in jedem Fall den ausgegebenen Fingerprint mit einer offiziellen
IONOS-Angabe, bevor du ihn als `SFTP_KNOWN_HOSTS` speicherst.
Der Workflow löscht keine Dateien auf dem Webspace. Du kannst ihn zum ersten
Mal unter **Actions > Deploy to IONOS > Run workflow** manuell starten und das
Ergebnis dort prüfen. Vor jedem Upload erzeugt `scripts/build.py` die Seiten
und die `sitemap.xml` neu. Die Sitemap verwendet `https://bahnberge.de` als
Hauptdomain und wird zusammen mit den übrigen Website-Dateien hochgeladen.

`.htaccess` zeigt bei unbekannten Adressen `404.html` an und komprimiert CSS,
JavaScript, SVG, XML und das Favicon, sofern der Webserver `mod_deflate`
unterstützt.

Außerdem legt `.htaccess` fest, wie lange Browser Dateien speichern: HTML wird
bei jedem Aufruf nachgefragt, eigene CSS- und JavaScript-Dateien bleiben eine
Stunde, Bilder und Favicon 7 Tage und `vendor` 30 Tage gespeichert. Nach einem
Update kann ein Besucher daher bis zu eine Stunde lang noch alte CSS- oder
JavaScript-Dateien sehen. Wird eine Bibliothek in `vendor` aktualisiert, sollte
sie einen neuen Pfad bekommen.

Vor dem Upload entfernt der Workflow `scripts`, `README.md`,
`images/Piktogramm.pptx` und `Bahn.jpg` aus seiner temporären Arbeitskopie.
Neue Dateien, die nicht öffentlich sein sollen, müssen in diesem Schritt
ergänzt werden. Zusätzlich sperrt `.htaccess` den Webzugriff auf `.py`-,
`.pyc`-, `.md`- und `.pptx`-Dateien.


## E-Mail-Versand des Kontaktformulars

Die Formulare auf `feedback.html` und `kontakt.html` senden an
`send-feedback.php`. Dieses Skript verwendet die PHP-Mailfunktion des IONOS-
Webhostings; Absender und Empfänger sind standardmäßig `info@bahnberge.de`.
Die E-Mail-Adresse der absendenden Person wird als Antwortadresse verwendet.
Es ist kein Web3Forms-Konto und kein im Browser gespeichertes Mailbox-Passwort
erforderlich.

Der automatische IONOS-Upload überträgt auch `send-feedback.php` und den
Ordner `private`. Die Mailadressen in `private/feedback-mail.php` sind bereits
auf `info@bahnberge.de` gesetzt. `private/.htaccess` sperrt den direkten
Webzugriff auf die Konfiguration; das PHP-Skript schützt sie zusätzlich vor
direktem Aufruf. Sende nach dem Upload ein Testformular über die gehostete
Website und prüfe den Posteingang sowie den Spam-Ordner.

Der IONOS-Webserver muss PHP-Mail mit der Absenderadresse der eigenen Domain
zulassen. Das Skript setzt `info@bahnberge.de` sowohl im `From`-Header als auch
als Envelope-Absender (`-f`), damit die gewünschte Adresse für sichtbaren
Absender und Rückläufer verwendet wird. Sollte IONOS den Versand über `mail()`
im gebuchten Tarif nicht zulassen oder die Nachricht nicht zustellen, kann der
Endpunkt auf authentifiziertes SMTP umgestellt werden; SMTP-Zugangsdaten
gehören ebenfalls nur in die nicht versionierte `private/feedback-mail.php`.

## Busanforderung bei Gipfeln

In `data/summits.js` kann bei jedem Gipfeleintrag `busRequired` auf `true` oder
`false` gesetzt werden. Bei `true` wird der Gipfel beim Ausgrauen so behandelt,
als wären für die Anreise 30 Minuten und ein Umstieg zusätzlich erforderlich.
Ohne Angabe oder bei `false` bleibt die bisherige Berechnung unverändert.

## Outdooractive-Links

Die Schaltfläche **Details** führt direkt zur externen Tour und öffnet sie in
einem neuen Tab. **Tour planen** führt separat zur internen Tourplanung. Die
externe URL steht beim jeweiligen Gipfel im Feld `tourLink`.
