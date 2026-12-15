# 🎥 Retro Brick Cam — Rozproszony System Wideo & Audio IoT (ESP32-S3 + Orange Pi PC Plus)

Autorski, wielowęzłowy system transmisji i rejestracji obrazu oraz dźwięku na żywo przez Internet z opcjonalnymi filtrami retro (**VHS Lata 90.** / **Taśma Super 8**), zamknięty w obudowie kamery z klocków (`16 × 7,4 × 6,7 cm`) oraz dedykowanego mini-telewizorka.

---

## 🏗 Architektura Systemu (4 Węzły)

System może pracować zarówno **stacjonarnie w domu**, jak i **w pełni mobilnie w terenie** (Orange Pi PC Plus zasilane z powerbanku w plecaku + hotspot Wi-Fi 2.4 GHz z telefonu + Cloudflare Tunnel).

```text
[1. KAMERA: ESP32-S3 N16R8 + OV3660 (7.5mm) + ICS-43434]
         │
         ▼  (Wi-Fi 2.4GHz / WebSocket: Wideo XGA 1024x768 @ 20MHz + Audio I2S 16kHz)
[2. SERWER BRZEGOWY: Orange Pi PC Plus + Pendrive USB + Cloudflare Tunnel]
         ├──► [PC / Telefon w dowolnym miejscu] (Panel WWW: 1024x768 + Audio + Filtry Retro + REC -> MP4)
         ├──► [3. MINI-TELEWIZOREK: Wemos D1 Mini ESP32 + ILI9341 2.4" + MAX98357] (320x240 + Audio)
         └──► [4. WIZJER W KLAPCE: ESP32-C3 Super Mini + ST7789 1.3"] (Podgląd 240x240, Deep Sleep)
```

---

## 🎞 Tryby Obrazu i Zapisu Wideo (Orange Pi + FFmpeg)

Serwer na Orange Pi PC Plus odbiera surowy strumień **XGA (1024×768)** z kamery i umożliwia przełączanie 3 profili obrazu na żywo oraz przy zapisie plików **`.mp4`** na pendrive USB:

1. **Tryb `CLEAN HD` (Natywny):** Pełna ostrość sensora OV3660 (1024×768) z czystym dźwiękiem cyfrowym I2S.
2. **Tryb `VHS 90s` (Camcorder Lata 90.):** Ciepła korekcja kolorów, rozmycie chrominancji (chroma bleed), ziarno analogowe, lekkie filtrowanie pasma audio oraz klasyczny **stempel z datą i godziną** (`PLAY ▶` + timestamp) w rogu ekranu.
3. **Tryb `SUPER 8` (Taśma Filmowa Kodak):** Kinowe przejścia tonalne, winietowanie, organiczne ziarno celuloidowe i klimat starej kamery na szpulki.

---

## 📂 Struktura Repozytorium

* **`1_server_orangepi/`** — Serwer przekaźnikowy w Pythonie (`aiohttp` / `websockets`), skalowanie w locie pod małe ekrany (`320×240` oraz `240×240`), panel WWW oraz zapis `.mp4` z filtrami (`FFmpeg`) na pendrive USB.
* **`2_camera_esp32s3/`** — Oprogramowanie głównej kamery w klockach (sensor OV3660 3MP w trybie XGA + mikrofon cyfrowy MEMS I2S ICS-43434 + przycisk funkcyjny REC).
* **`3_tv_receiver_esp32/`** — Oprogramowanie przenośnego mini-telewizorka (odbiór strumienia 320×240 na ekranie ILI9341 + odtwarzanie dźwięku przez wzmacniacz MAX98357 i głośnik 3W 8Ω).
* **`4_viewfinder_esp32c3/`** — Oprogramowanie miniaturowego wizjera w otwieranej klapce kamery (ekran 1.3" IPS ST7789 240×240 + obsługa trybu głębokiego uśpienia `Deep Sleep`).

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
| *Przycisk Wake-Up* | `IO2` + `GND` | Wybudzanie / usypianie wizjera (Deep Sleep) |

---

## 🔋 Zasilanie Akumulatorowe (2 Niezależne Gałęzie)

Aby uniknąć prowadzenia przewodów przez zawias otwieranej klapki oraz zapewnić stabilną pracę pod obciążeniem Wi-Fi, kamera posiada dwa niezależne obwody zasilania:

1. **Gałąź Główna (Korpus — ESP32-S3 + OV3660 + ICS-43434):**
   * **Ogniwo:** Akumulator Li-Po `3.7V 3000mAh` (rozmiar `805060` — `8 × 50 × 60 mm`, z układem PCM).
   * **Przetwornica / Ładowarka:** Moduł **TP4056 + Step-Up USB-C (2 w 1)** wyregulowany potencjometrem na stałe **`5.0V`**.
   * **Wyłącznik:** Przełącznik kołyskowy **`KCD11`** na linii `VO+` → `5V` (wkomponowany w tylną ściankę klocków).
2. **Gałąź Wizjera (Otwierana klapka — ESP32-C3 + ST7789 1.3"):**
   * **Ogniwo:** Akumulator Li-Po `3.7V 1200mAh` (rozmiar `103040` — `10 × 30 × 40 mm`, z układem PCM).
   * **Przetwornica / Ładowarka:** Moduł **TP4056 + Step-Up USB-C (2 w 1)** wyregulowany na **`5.0V`** (lub bezpośrednie zasilanie z `TP4056` + tryb `Deep Sleep` wybudzany mikroprzełącznikiem chwilowym `tact-switch`).

---

## 🗺 Roadmapa Projektu

- [x] **Etap 0:** Dobór podzespołów, testy optyki OV3660 (XGA 1024×768 @ 20 MHz), zaprojektowanie zasilania 2-gałęziowego i architektury systemu.
- [x] **Etap 1:** Serwer przekaźnikowy na Orange Pi PC Plus (`server.py`), panel WWW na PC, filtry retro (`VHS 90s` / `Super 8`) oraz zapis MP4 na pendrive.
- [x] **Etap 2:** Oprogramowanie głównej kamery ESP32-S3-CAM (wideo XGA + audio I2S ICS-43434).
- [ ] **Etap 3:** Uruchomienie mini-telewizorka (Wemos D1 Mini + ILI9341 + MAX98357).
- [ ] **Etap 4:** Uruchomienie wizjera w klapce (ESP32-C3 Super Mini + ST7789 1.3" + Deep Sleep).
- [ ] **Etap 5:** Zdalny dostęp przez Internet (Cloudflare Tunnel na Orange Pi PC Plus pod kątem pracy mobilnej w plecaku).
- [ ] **Etap 6:** Montaż docelowy wszystkich modułów, wyfrezowanie otworu na obiektyw 7.5 mm i osadzenie zasilania wewnątrz obudowy z klocków.

---

## 🚀 Szybki Start (Uruchomienie 1 komendą na Orange Pi)

Aby uruchomić jednocześnie **serwer wideo/audio (`server.py`)** oraz **publiczny tunel internetowy (`Cloudflare Tunnel`)** w tle, wpisz na Orange Pi PC Plus:

```bash
cd ~/retro-brick-cam-system && ./start_cam.sh
```

* **Podgląd lokalny (w tej samej sieci Wi-Fi):** `http://10.160.206.61:8088`
* **Podgląd zdalny przez Internet:** Skrypt automatycznie wyświetli w terminalu świeży adres `https://...trycloudflare.com` oraz zapisze go na pendrive w pliku `/mnt/retro_cam_recordings/AKTUALNY_LINK.txt`.
* **Zatrzymanie wszystkiego:** `pkill -f "server.py|cloudflared"`
