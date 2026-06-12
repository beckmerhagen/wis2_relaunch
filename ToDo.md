Speichere bei den deutscchen Gezeitenpegeln die verschiedenen Vergleichswerte in SignificantWaterLevel
So hatte ich es in der alten Version verarbeitet

              elif satzart == 'D01':
                    tmp_nn_add = float(data[2].replace(
                        " ", ""))  # Pegelnullpunkt unter Normalhöhennull
                elif satzart == 'D03':
                    tmp_lat_sub = float(data[2].replace(
                        " ", ""))  # Seekartennull über Pegelnullpunkt
                elif satzart == 'G01':
                    tmp_hw_aw = float(data[2].replace(
                        " ", ""))  # mittleres Hochwasser
                elif satzart == 'G02':
                    tmp_lw_aw = float(data[2].replace(
                        " ", ""))  # mittleres Niedrigwasser

              tmp_tideType = 'HW' if data[3] == 'H' else 'LW'
              tmp_pnp = float(data[7].replace(" ", ""))
              tmp_lat = tmp_pnp - tmp_lat_sub
              tmp_nn = tmp_pnp + tmp_nn_add
              tmp_aw = tmp_pnp - tmp_hw_aw if tmp_tideType == 'HW' else tmp_pnp - tmp_lw_aw

Vorsicht: bei BSH kann der Tide-Wert auf PNP oder SKN bezogen sein.
C03#Höhenniveau:#PNP#
C03#Höhenniveau:#SKN#
C03 Hˆhenniveau: die Hˆhen sind bezogen auf das Bezugsniveau
                     NHN = Normalhˆhennull  SKN = Seekartennull
                     PNP = Pegelnullpunkt
    C04 EinheitZeit: Maﬂeinheit der Zeiten                   [Stunden:Minuten]
    C05 EinheitHˆhe: Maﬂeinheit der Hˆhen                    [m  dm  cm  mm  ft]
    D01 PNP u. NHN : Pegelnullpunkt unter Normalhˆhennull    [m]
    D02 SKN u. NHN : Seekartennull  unter Normalhˆhennull    [m]
    D03 SKN ¸. PNP : Seekartennull  ¸ber  Pegelnullpunkt     [m]
    F01 MHWI       : mittleres Hochwasserintervall           [Std:min]
    F02 MNWI       : mittleres Niedrigwasserintervall        [Std:min]
    G01 MHW        : mittleres Hochwasser                    [m]
    G02 MNW        : mittleres Niedrigwasser                 [m]


Bei den Dänen:
# Reference:    Chart Datum = Mean Sea Level (MSL)
# LAT:            -20.8 cm (rel. to MSL)
# MLWS:           -13.9 cm (rel. to MSL)
# Z0:               0.7 cm (rel. to MSL)
# Form factor:      0.19 : semidiurnal tide
# Parameter:    Tidal height at high and low water [cm]

Bei den Holländern:
<reference>NAP</reference>


Dein Projekt ist äußerst sinnvoll – gerade im grenzüberschreitenden Kontext ist die Vereinheitlichung von Referenzsystemen für Gezeiten-Vorhersagen eine notwendige, aber technisch und fachlich anspruchsvolle Aufgabe. Dass du die Daten aus Deutschland (BSH), Dänemark und den Niederlanden zusammenführst, bringt zwangsläufig die Herausforderung mit sich, unterschiedliche Höhenniveaus konsistent zu behandeln.

⸻

💡 Ziel: Einheitliches Referenzsystem (z. B. PNP)

Du möchtest:
	•	die Vorhersagedaten auf ein gemeinsames Referenzsystem (idealerweise PNP) normieren,
	•	pro Pegel die Abweichungen zu den anderen Referenzsystemen dokumentieren und
	•	dem Client diese Differenzen mitsamt Originaldaten anzeigen.

Das ist konzeptionell sauber und fördert Transparenz und Nachvollziehbarkeit.

⸻

📏 Überblick über die Referenzsysteme

Land	Referenzsystem(e)	Beschreibung / Bezug
Deutschland (BSH)	NHN, SKN, PNP	NHN = amtliches Höhennetz, SKN = Seekartennull, PNP = Pegelnullpunkt
Dänemark	LAT, MSL, Z0	LAT = Lowest Astronomical Tide, MSL = Mean Sea Level, Z0 = mittlerer Wasserstand
Niederlande	NAP	Normaal Amsterdams Peil (nationales Bezugssystem, entspricht ungefähr NHN)


⸻

🧮 Beispielhafte Umrechnungen

Du kannst aus den BSH-Daten etwa:
	•	PNP relativ zu NHN (D01),
	•	SKN relativ zu NHN (D02) und
	•	SKN relativ zu PNP (D03) ableiten.

Beispiel:
Wenn
	•	D01 = -5.10 m → PNP liegt 5.10 m unter NHN
	•	D03 = 0.30 m → SKN liegt 0.30 m über PNP
→ Dann liegt SKN 4.80 m unter NHN.

Für Dänemark:
	•	LAT ist 140.6 cm unter MSL
	•	Z0 (äquivalent zu MSL bei gemischten Tiden) liegt 193.8 cm über MSL
→ Höhendifferenzen kannst du von LAT auf MSL und umgekehrt umrechnen.

⸻

🗃 Vorschlag für die Datenbankstruktur

Tabelle: stations

Spalte	Typ	Beschreibung
id	INT	Primärschlüssel
name	TEXT	Name der Station
country	TEXT	DE / DK / NL
lat	REAL	Breite
lon	REAL	Länge

Tabelle: reference_levels

Spalte	Typ	Beschreibung
station_id	INT	Fremdschlüssel auf stations.id
reference_name	TEXT	z. B. NHN, SKN, LAT, NAP
rel_to_pnp	REAL	Differenz in Metern zum Pegelnullpunkt (PNP)
rel_to_nhn	REAL	Differenz in Metern zu NHN (soweit bekannt)
rel_to_msl	REAL	Differenz zu MSL
note	TEXT	Freitext für Sonderfälle oder Unsicherheiten

Tabelle: tide_predictions

Spalte	Typ	Beschreibung
station_id	INT	Fremdschlüssel auf stations.id
datetime	DATETIME	Zeitangabe (idealerweise UTC)
value_raw	REAL	Originalwert (in Original-Referenzsystem)
value_pnp	REAL	Umgerechneter Wert auf PNP
reference_used	TEXT	z. B. NAP, LAT, SKN etc.
tide_type	TEXT	HW / LW / etc.


⸻

🧠 Zusätzliche Hinweise
	•	NAP ≈ NHN: Du kannst die NAP-Daten der Niederländer mit NHN annähernd gleichsetzen, es sei denn du brauchst Zentimeter-Genauigkeit.
	•	LAT als tiefster Bezug: In nautischen Karten ist LAT meist das unterste Referenzniveau, das “immer nass” ist. Eine Umrechnung auf PNP muss über MSL/NHN erfolgen.
	•	Z0 bei Dänen: Das ist der lokale mittlere Pegel („Chart datum offset“); hilfreich als Bezugspunkt, aber nicht universell standardisiert.

⸻

🛠 Nächste Schritte
	1.	Kompiliere die Umrechnungsfaktoren für jede Station und jedes System.
	2.	Erzeuge eine Normalisierungsfunktion, z. B.:

def normalize_to_pnp(value, reference, station_id):
    delta = get_delta_to_pnp(reference, station_id)
    return value + delta


	3.	Visualisiere die Differenzen im Client, z. B.:
	•	Höhenkurve in mehreren Systemen
	•	Tooltips mit Referenzdetails
	•	Auswahl des Ziel-Referenzsystems durch den User

⸻




✅ Deine geplanten Views
	1.	Kartenansicht der Pegel
	•	Marker je Pegel
	•	Farblich differenziert nach Wasserstand oder Zustand (z. B. normal / hoch / kritisch)
	•	Optional: Clustering bei hoher Dichte
	2.	Liste der Wasserstände (Pegelonline)
	•	Gruppiert nach Fluss (Water.name)
	•	Sortiert nach water_km (flussabwärts / aufwärts)
	•	Anzeige aktueller Messwerte, evtl. Trend (steigend/fallend)
	3.	Gezeiten-Ansicht
	•	Sortiert nach Region → Water → Gauge
	•	Darstellung der letzten / nächsten Hoch- und Niedrigwasser

⸻

💡 Weitere View-Ideen für den PoC oder eine spätere Version

4. Suchfunktion und Filter
	•	Freitextsuche nach Pegelname, Fluss oder Region
	•	Filter nach Parameter (Wasserstand, Temperatur …), Region, Anbieter (z. B. Pegelonline)

5. Favoriten-Ansicht
	•	Nutzer kann bestimmte Pegel als Favoriten markieren
	•	Schneller Zugriff auf bevorzugte Standorte

6. Detailansicht eines Pegels
	•	Zeitreihe aktueller Wasserstände (z. B. letzte 24h oder 7 Tage)
	•	Charakteristische Wasserstände (z. B. HHW, MNW, PNP)
	•	Metadaten: Fluss, Region, Kilometrierung, Betreiber

7. Alarmfunktion / Benachrichtigungen
	•	Nutzer kann Grenzwerte definieren (z. B. HHW überschritten)
	•	Push-Benachrichtigung bei kritischen Ereignissen

8. Vergleichsansicht
	•	Auswahl von zwei oder mehr Pegeln zur direkten Gegenüberstellung der Werte
	•	Evtl. auch im Kontext von Einzugsgebieten (z. B. Aller → Weser)

9. Integration mit Vorhersagen
	•	Darstellung von Forecasts, wenn verfügbar
	•	Visualisierung von Trends in der Karten- oder Listenansicht

10. Export / Teilen
	•	Wasserstandsinformation als Bild oder Link exportieren und teilen (für Feuerwehr, Schifffahrt, Bürgerdienste etc.)

⸻

🧱 Technologische Umsetzung (Vorschlag für PoC)
	•	Frontend: React (mit TypeScript), optimiert für Mobile
	•	UI-Komponenten: Shadcn/UI oder Material UI
	•	Karten: Leaflet oder Mapbox GL JS
	•	Backend: Django mit REST-API (du hast die Daten schon perfekt aufbereitet)
	•	Authentifizierung über Token
	•	API-Endpoints für Pegel, Regionen, Wasserstände etc.
	•	Datenhaltung: PostgreSQL mit PostGIS (später für Geofunktionen nützlich)
	•	Deployment: Vercel/Netlify (Frontend), Render/Heroku (Backend) – oder lokal im Docker-Setup

⸻
