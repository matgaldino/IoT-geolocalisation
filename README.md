# 📡 Système de Géolocalisation par WiFi avec ESP32 et LoRaWAN

<p align="center">
  <img src="Images/intervalo.jpg" alt="Radar 2D VGA" width="500">
</p>


## 📋 Présentation du Projet

Ce projet implémente un système de géolocalisation basé sur les réseaux WiFi détectés par un microcontrôleur ESP32. Les données sont transmises via LoRaWAN (The Things Network) vers un serveur FastAPI qui estime la position géographique en croisant les informations avec une base de données d'access points WiFi (WiGLE).

### 🎯 Objectifs

- Scanner les réseaux WiFi environnants avec un ESP32
- Transmettre les données via LoRaWAN (longue portée, faible consommation)
- Estimer la position géographique par algorithme de centroïde pondéré
- Visualiser les positions en temps réel sur une carte interactive

---

## 🏗️ Architecture du Système

### Composants Matériels

| Composant | Fonction |
|-----------|----------|
| **ESP32** | Microcontrôleur principal, scan WiFi |
| **Module LoRa-E5** | Communication LoRaWAN (868 MHz - EU) |

### Composants Logiciels

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| **Firmware ESP32** | Arduino C++ | Scan WiFi + envoi LoRa |
| **The Things Network** | LoRaWAN Network Server | Gateway LoRa → Internet |
| **Ngrok** | Tunnel HTTP | Exposition locale → webhook TTN |
| **Serveur FastAPI** | Python 3.11+ | API REST + traitement données |
| **SQLite** | Base de données | Stockage positions + APs WiFi |
| **Interface Web** | HTML/JS + Leaflet.js | Visualisation carte interactive |

<p align="center">
  <img src="Images/architecture.jpg" alt="Radar 2D VGA" width="500">
</p>

---

## 🔄 Flux de Données

```
[ESP32] ──(WiFi Scan)──> [Liste MAC + RSSI]
   │
   └──(LoRaWAN EU868)──> [LoRa-E5 Module]
                              │
                              └──(LoRaWAN)──> [The Things Network]
                                                │
                                                └──(HTTP Webhook)──> [Ngrok Tunnel]
                                                                         │
                                                                         └──> [FastAPI Server]
                                                                                │
                                                                                ├──(SQL Query)──> [SQLite DB]
                                                                                │                   └─ location.db
                                                                                │                   └─ wigle data
                                                                                │
                                                                                ├──(Algorithme)──> [Centroïde Pondéré]
                                                                                │
                                                                                └──(HTTP GET)──> [Interface Web]
                                                                                                   └─ Leaflet Map
```

---

## 📡 Protocoles de Communication

### 1. ESP32 ↔ Module LoRa-E5
- **Protocol**: UART (Serial)
- **Pins**: RX2(GPIO16), TX2(GPIO17)
- **Baud Rate**: 9600
- **Format**: Commandes AT (ex: `AT+MSGHEX=...`)

### 2. LoRa-E5 ↔ The Things Network
- **Protocol**: LoRaWAN 1.0.3
- **Région**: EU868 (863-870 MHz)
- **Activation**: OTAA (Over-The-Air Activation)
- **Data Rate**: DR3 (SF9BW125 - 5470 bps)
- **Port**: 1
- **Payload**: HEX (5 × 7 bytes = 35 bytes max)

### 3. TTN ↔ Serveur FastAPI
- **Protocol**: HTTP/HTTPS
- **Méthode**: POST (webhook)
- **Endpoint**: `https://<ngrok-url>/ttn/uplink`
- **Format**: JSON (payload décodé par TTN)
- **Tunnel**: Ngrok (exposition locale)

### 4. Serveur ↔ Base de Données
- **Protocol**: SQLite (fichier local)
- **Driver**: Python `sqlite3`
- **Fichier**: `Data/location.db`

### 5. Client Web ↔ Serveur
- **Protocol**: HTTP/1.1
- **Endpoints**:
  - `GET /` - Status
  - `GET /map` - Interface HTML
  - `GET /positions/latest` - Dernière position
  - `GET /positions?start=...&end=...` - Historique
- **Format**: JSON
- **Polling**: 5 secondes (temps réel)

---

## 🗃️ Structure de la Base de Données

### Tables Principales

#### `uplinks`
Stocke chaque transmission LoRa reçue
```sql
CREATE TABLE uplinks (
    uplink_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL
);
```

#### `wifi_readings`
Lectures WiFi brutes de chaque uplink
```sql
CREATE TABLE wifi_readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    uplink_id INTEGER,
    bssid TEXT NOT NULL,
    rssi INTEGER NOT NULL,
    FOREIGN KEY (uplink_id) REFERENCES uplinks(uplink_id)
);
```

#### `wifi_access_points`
Base de données WiGLE (access points connus)
```sql
CREATE TABLE wifi_access_points (
    bssid TEXT PRIMARY KEY,
    ssid TEXT,
    lat REAL,
    lon REAL
);
```

#### `positions`
Positions estimées calculées
```sql
CREATE TABLE positions (
    position_id INTEGER PRIMARY KEY AUTOINCREMENT,
    uplink_id INTEGER,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (uplink_id) REFERENCES uplinks(uplink_id)
);
```

---

## 🧮 Algorithme de Localisation

### Centroïde Pondéré (Weighted Centroid)

**Principe**: Calculer la position comme une moyenne pondérée des coordonnées des access points détectés, en donnant plus de poids aux signaux forts (APs proches).

**Formule**:
```
latitude_estimée  = Σ(lat_i × w_i) / Σ(w_i)
longitude_estimée = Σ(lon_i × w_i) / Σ(w_i)

où w_i = (RSSI_i + 100)²
```

**Étapes**:
1. Pour chaque AP détecté, récupérer ses coordonnées GPS de la base WiGLE
2. Convertir RSSI en poids: `w = (RSSI + 100)²`
   - RSSI varie de -100 dBm (faible) à 0 dBm (fort)
   - Le poids quadratique amplifie l'importance des signaux forts
3. Calculer la moyenne pondérée des coordonnées

**Exemple**:
```
AP1: lat=48.940, lon=2.305, RSSI=-30 → w=4900
AP2: lat=48.942, lon=2.308, RSSI=-80 → w=400

Position = (48.940×4900 + 48.942×400) / (4900+400)
         ≈ (239,860 + 19,576.8) / 5,300
         ≈ 48.9403°N, 2.3053°E
```

---

## 📦 Structure du Projet

```
PROJET/
├── Codes/
│   ├── __init__.py                 # Package marker
│   ├── clean_wigle_csv.py          # Nettoyage données WiGLE
│   ├── database.py                 # Gestion SQLite
│   ├── download_wigle.py           # Téléchargement WiGLE API
│   ├── init_db.py                  # Initialisation DB
│   ├── localization.py             # Algorithme centroïde
│   └── map.html                    # Interface web Leaflet
│
├── Data/
│   ├── dbrt.csv                    # Données WiGLE (source)
│   ├── location.db                 # Base SQLite
│   ├── wigle_paris.csv             # Export WiGLE Paris
│   └── wigle.csv                   # Données WiGLE traitées
│
├── SendLora/
│   └── SendLora.ino                # Firmware ESP32
│
├── main.py                         # Serveur FastAPI
├── requirements.txt                # Dépendances Python
├── README.md                       # Documentation
└── .env                            # Variables d'environnement
```

---

## 🚀 Installation et Configuration

### 1. Prérequis

- **Hardware**: ESP32 + Module LoRa-E5
- **Software**: 
  - Python 3.11+
  - Arduino IDE
  - Compte The Things Network
  - Compte WiGLE (API token)

### 2. Configuration ESP32

#### Matériel
```
ESP32          LoRa-E5
────────────────────────
GPIO 16 (RX2) → TX
GPIO 17 (TX2) → RX
3.3V          → VCC
GND           → GND
```

#### Firmware
1. Ouvrir `SendLora/SendLora.ino` dans Arduino IDE
2. Configurer les credentials LoRaWAN:
```cpp
const char* DEV_EUI = "70B3D57ED0073221";
const char* APP_EUI = "0000000000000000";
const char* APP_KEY = "6143169A89547074C3E84B12FDE1AC4B";
```
3. Téléverser sur l'ESP32

### 3. Configuration The Things Network

1. Créer une application TTN
2. Enregistrer un device (OTAA)
3. Configurer le payload formatter:

```javascript
function decodeUplink(input) {
  const bytes = input.bytes;
  const networks = [];

  // 7 bytes: 6 (MAC) + 1 rssi
  const ENTRY_SIZE = 7;

  if (bytes.length % ENTRY_SIZE !== 0) {
    return {
      errors: ["Invalid payload length"],
    };
  }

  const count = bytes.length / ENTRY_SIZE;

  for (let i = 0; i < count; i++) {
    const offset = i * ENTRY_SIZE;

    // Extract MAC
    const macBytes = bytes.slice(offset, offset + 6);
    const mac = macBytes
      .map(b => ("0" + b.toString(16)).slice(-2))
      .join(":")
      .toUpperCase();

    // RSSI (unsigned → negative)
    const rssi_unsigned = bytes[offset + 6];
    const rssi = rssi_unsigned - 256;

    networks.push({
      bssid: mac,
      rssi: rssi,
    });
  }

  return {
    data: {
      wifi: networks
    }
  };
}

```

4. Ajouter webhook:
   - URL: `https://<votre-ngrok-url>/ttn/uplink`
   - Method: POST

### 4. Configuration Serveur Python

#### Installation
```bash
# Clone ou extraction du projet
cd PROJET

# Créer environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# Installer dépendances
pip install -r requirements.txt
```

#### Variables d'environnement (`.env`)
```env
WIGLE_API_NAME=your_wigle_username
WIGLE_API_KEY=your_wigle_api_token
```

#### Initialisation base de données
```bash
# Importer données WiGLE
python -m Codes.init_db
```

### 5. Lancement

#### Terminal 1: Serveur FastAPI
```bash
python main.py
# ou avec uvicorn:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### Terminal 2: Ngrok
```bash
ngrok http 8000
```

Copier l'URL HTTPS générée et la configurer dans le webhook TTN.

### 6. Accès Interface Web

Ouvrir dans navigateur:
```
http://localhost:8000/map
```

---

## 📊 Utilisation

### Modes de Visualisation

#### 1. Dernière Position
- Cliquer sur **"Dernière position"**
- Affiche le point le plus récent

#### 2. Intervalle Temporel
- Définir **Début** et **Fin**
- Cliquer **"Charger l'intervalle"**
- Affiche le trajet complet

#### 3. Temps Réel
- Cliquer **"Démarrer temps réel"**
- Mise à jour automatique toutes les 5 secondes
- Cliquer **"Arrêter temps réel"** pour stopper

#### 4. Vider la Carte
- Cliquer **"Vider"** pour réinitialiser

---

## 🔧 API Endpoints

### Status
```http
GET /
```
Retourne le statut du serveur.

### Interface Web
```http
GET /map
```
Page HTML de visualisation.

### Webhook TTN
```http
POST /ttn/uplink
Content-Type: application/json

{
  "received_at": "2026-01-23T14:30:00.000Z",
  "uplink_message": {
    "decoded_payload": {
      "wifi": [
        {"mac": "AA:BB:CC:DD:EE:FF", "rssi": -45},
        {"mac": "11:22:33:44:55:66", "rssi": -67}
      ]
    }
  }
}
```

**Réponse**:
```json
{
  "status": "ok",
  "uplink_id": 123,
  "reseaux_recus": 5,
  "lectures_sauvegardees": 5,
  "matches_dans_base": 3,
  "position_id": 45
}
```

### Dernière Position
```http
GET /positions/latest
```

**Réponse**:
```json
{
  "status": "ok",
  "data": {
    "position_id": 45,
    "uplink_id": 123,
    "lat": 48.942072,
    "lon": 2.305845,
    "timestamp": "2026-01-23T14:30:00Z"
  }
}
```

### Positions par Intervalle
```http
GET /positions?start=2026-01-23T10:00:00Z&end=2026-01-23T18:00:00Z
```

**Réponse**:
```json
{
  "status": "ok",
  "count": 15,
  "data": [
    {
      "position_id": 31,
      "uplink_id": 108,
      "lat": 48.940512,
      "lon": 2.304123,
      "timestamp": "2026-01-23T10:15:00Z"
    },
    ...
  ]
}
```

---

## 🔍 Filtrage des Réseaux

Le firmware ESP32 filtre automatiquement:

### Hotspots / Téléphones Portables
- **Détection**: Bit U/L (Universal/Local) du MAC
- **Critère**: Si `MAC[0] & 0x02 == 1` → ignoré
- **Raison**: Position mobile, non dans WiGLE

**Exemple**:
```
MAC: 02:xx:xx:xx:xx:xx → Hotspot (ignoré)
MAC: 00:xx:xx:xx:xx:xx → AP fixe (utilisé)
```

---

## 📚 Technologies Utilisées

### Backend
- **FastAPI** - Framework web moderne
- **Uvicorn** - Serveur ASGI
- **SQLite3** - Base de données embarquée
- **Requests** - Client HTTP pour WiGLE API
- **python-dotenv** - Gestion variables d'environnement

### Frontend
- **Leaflet.js** 1.9.4 - Bibliothèque cartographique
- **OpenStreetMap** - Tuiles de carte

### Firmware
- **Arduino Core ESP32** - Framework ESP32
- **WiFi.h** - Scan réseaux WiFi
- **HardwareSerial** - Communication UART

### Infrastructure
- **The Things Network** - Network Server LoRaWAN
- **Ngrok** - Tunnel HTTP sécurisé

---