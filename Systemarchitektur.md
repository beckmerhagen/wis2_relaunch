```mermaid
graph TD
  subgraph Externe_Datenquellen
    Pegelonline["Pegelonline API"]
    BSH["BSH API"]
    Denmark["Dänemark API"]
    Holland["Holland API"]
  end

  subgraph Backend["Django-Anwendung"]
    Importer["Importer: import_pegelonline.py"]
    Models["Django Models (models.py)"]
    Admin["Django Admin (admin.py)"]
    Views["Views / APIs"]
    Commands["Management Commands"]
  end

  subgraph Datenbank
    DB["PostgreSQL / SQLite"]
  end

  subgraph Frontend
    AdminUI["Django Admin UI"]
    UI["Benutzeroberfläche (optional)"]
  end

  %% Datenfluss
  Pegelonline --> Importer
  BSH --> Importer
  Denmark --> Importer
  Holland --> Importer

  Importer --> Models
  Importer --> DB
  Models --> DB
  Admin --> Models
  Views --> Models
  Commands --> Models

  AdminUI --> Admin
  UI --> Views