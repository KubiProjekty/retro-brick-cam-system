# retro-brick-cam-system
System wideo i audio IoT na ESP32-S3-CAM, Orange Pi PC Plus i LCD

# 🎥 Retro Brick Cam — Rozproszony System Wideo & Audio IoT (ESP32-S3 + Orange Pi PC Plus)

Autorski, wielowęzłowy system transmisji i rejestracji obrazu oraz dźwięku na żywo przez Internet, zamknięty w obudowie kamery z klocków (16 × 7,4 × 6,7 cm) oraz dedykowanego mini-telewizorka retro.

## 🏗 Architektura Systemu (4 Węzły)

```text
[1. KAMERA: ESP32-S3 N16R8 + OV3660 + ICS-43434]
         │
         ▼  (Wi-Fi / WebSocket: Wideo XGA 1024x768 + Audio I2S 16kHz)
[2. SERWER BRZEGOWY: Orange Pi PC Plus + Pendrive USB]
         ├──► [PC / Telefon] (Panel WWW: 1024x768 + Audio + Przycisk REC -> MP4)
         ├──► [3. MINI-TELEWIZOREK: Wemos D1 Mini ESP32 + ILI9341 2.4" + MAX98357] (320x240 + Audio)
         └──► [4. WIZJER W KLAPCE: ESP32-C3 Super Mini + ST7789 1.3"] (Podgląd 240x240)
```

---

## 📂 Struktura Repozytorium

* **`1_server_orangepi/`** — Serwer przekaźnikowy w Pythonie (`aiohttp` / `websockets`), skalowanie w locie pod małe ekrany, panel WWW oraz zapis nagrań `.mp4` (FFmpeg) na nośnik USB.
* **`2_camera_esp32s3/`** — Oprogramowanie głównej kamery w klockach (sensor OV3660 3MP w trybie XGA + mikrofon cyfrowy MEMS I2S ICS-43434).
* **`3_tv_receiver_esp32/`** — Oprogramowanie przenośnego mini-telewizorka (odbiór strumienia 320×240 na ekranie ILI9341 + odtwarzanie dźwięku przez wzmacniacz MAX98357 i głośnik 3W 8Ω).
* **`4_viewfinder_esp32c3/`** — Oprogramowanie miniaturowego wizjera w otwieranej klapce kamery (ekran 1.3" IPS ST7789 240×240).

---

## 🔌 Schematy Połączeń Sprzętowych

### 1. Kamera Główna: ESP32-S3 N16R8 + OV3660 + ICS-43434

| Pin ICS-43434 | Pin ESP32-S3 | Funkcja |
| :--- | :--- | :--- |
| **VDD** | `3.3V` | Zasilanie |
| **GND** | `GND` | Masa |
| **L/R** | `GND` | Wybór kanału lewego |
| **WS** | `IO1` | Word Select (LRCLK) |
| **SCK** | `IO2` | Zegar I2S (BCLK) |
| **SD** | `IO42` | Dane cyfrowe audio |

### 2. Mini-Telewizorek: Wemos D1 Mini ESP32 + ILI9341 (2.4") + MAX98357

| Moduł | Pin Modułu | Pin Wemos D1 Mini ESP32 |
| :--- | :--- | :--- |
| **ILI9341** | `VCC` / `LED` | `3.3V` |
| **ILI9341** | `GND` | `GND` |
| **ILI9341** | `CS` | `IO5` |
| **ILI9341** | `RESET` | `IO4` |
| **ILI9341** | `DC` | `IO2` |
| **ILI9341** | `SDI (MOSI)` | `IO23` |
| **ILI9341** | `SCK` | `IO18` |
| **MAX98357** | `VIN` / `GND` | `5V` / `GND` |
| **MAX98357** | `LRC` | `IO25` |
| **MAX98357** | `BCLK` | `IO26` |
| **MAX98357** | `DIN` | `IO22` |

### 3. Wizjer w Klapce: ESP32-C3 Super Mini + ST7789 (1.3" 7-pin)

| Pin ST7789 | Pin ESP32-C3 | Funkcja |
| :--- | :--- | :--- |
| **VCC** / **BLK** | `3.3V` | Zasilanie i podświetlenie |
| **GND** | `GND` | Masa |
| **SCL** | `IO4` | Zegar SPI (SCK) |
| **SDA** | `IO6` | Dane SPI (MOSI) |
| **RES** | `IO1` | Reset |
| **DC** | `IO3` | Data / Command |

---

## 🗺 Roadmapa Projektu

- [x] **Etap 0:** Dobór podzespołów, testy optyki OV3660 (XGA 1024×768 @ 20 MHz) i architektury systemu.
- [ ] **Etap 1:** Serwer przekaźnikowy na Orange Pi PC Plus (`server.py`), panel WWW na PC oraz zapis MP4 na pendrive.
- [ ] **Etap 2:** Oprogramowanie głównej kamery ESP32-S3-CAM (wideo XGA + audio I2S ICS-43434).
- [ ] **Etap 3:** Uruchomienie mini-telewizorka (Wemos D1 Mini + ILI9341 + MAX98357).
- [ ] **Etap 4:** Uruchomienie wizjera w klapce (ESP32-C3 Super Mini + ST7789 1.3").
- [ ] **Etap 5:** Zdalny dostęp przez Internet (tunel szyfrowany z Orange Pi PC Plus).
- [ ] **Etap 6:** Montaż docelowy wszystkich modułów i zasilania wewnątrz obudowy z klocków.
