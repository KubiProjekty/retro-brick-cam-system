#include "esp_camera.h"
#include <WiFi.h>
#include <ESPmDNS.h>

// ==========================================
// 1. WPISZ SWOJE DANE WI-FI (2.4 GHz):
// ==========================================
const char* ssid = "TWOJA_NAZWA_WIFI";
const char* password = "TWOJE_HASLO_WIFI";

const char* server_host = "orangepipcplus";
const uint16_t tcp_port = 8089;

// ==========================================
// 2. PINY KAMERY (ESP32-S3-EYE / N16R8):
// ==========================================
#define PWDN_GPIO_NUM  -1
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM  15
#define SIOD_GPIO_NUM  4
#define SIOC_GPIO_NUM  5
#define Y2_GPIO_NUM    11
#define Y3_GPIO_NUM    9
#define Y4_GPIO_NUM    8
#define Y5_GPIO_NUM    10
#define Y6_GPIO_NUM    12
#define Y7_GPIO_NUM    18
#define Y8_GPIO_NUM    17
#define Y9_GPIO_NUM    16
#define VSYNC_GPIO_NUM 6
#define HREF_GPIO_NUM  7
#define PCLK_GPIO_NUM  13

WiFiClient client;
IPAddress serverIp;

void setupCamera() {
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.frame_size = FRAMESIZE_VGA; // 640x480 — pełna płynność 25-30 FPS
  config.pixel_format = PIXFORMAT_JPEG;
  config.grab_mode = CAMERA_GRAB_LATEST;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.jpeg_quality = 9;
  config.fb_count = 3;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Błąd kamery: 0x%x\n", err);
    return;
  }

  sensor_t * s = esp_camera_sensor_get();
  if (s != NULL) {
    s->set_sharpness(s, 2);
    s->set_denoise(s, 1);
    s->set_lenc(s, 1);
    s->set_gainceiling(s, (gainceiling_t)6);
    s->set_aec2(s, 0);
    s->set_exposure_ctrl(s, 1);
    s->set_aec2(s, 0);
    s->set_exposure_ctrl(s, 1);
  }
  Serial.println("Kamera OV3660 gotowa (VGA 640x480 RAW TCP 30 FPS)!");
}

void setup() {
  Serial.begin(115200);
  setupCamera();

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    Serial.print(".");
  }
  Serial.println("\nPołączono z WiFi!");

  MDNS.begin("esp32-brick-cam");
  while (serverIp.toString() == "0.0.0.0") {
    serverIp = MDNS.queryHost(server_host);
    if (serverIp.toString() == "0.0.0.0") delay(500);
  }
  Serial.printf("Znaleziono Orange Pi: %s\n", serverIp.toString().c_str());
}

void loop() {
  if (!client.connected()) {
    if (client.connect(serverIp, tcp_port)) {
      client.setNoDelay(true);
      Serial.println("[TCP] Połączono z serwerem Orange Pi (30 FPS)!");
    } else {
      delay(1000);
      return;
    }
  }

  camera_fb_t * fb = esp_camera_fb_get();
  if (fb) {
    uint8_t header[5];
    header[0] = 0x01;
    uint32_t len = fb->len;
    memcpy(header + 1, &len, 4);

    client.write(header, 5);
    client.write(fb->buf, fb->len);
    esp_camera_fb_return(fb);
  }
}
