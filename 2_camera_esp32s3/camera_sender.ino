#include "esp_camera.h"
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <driver/i2s.h>

// ==========================================
// 1. WPISZ SWOJE DANE WI-FI (2.4 GHz):
// ==========================================
const char* ssid = "TWOJA_NAZWA_WIFI";
const char* password = "TWOJE_HASLO_WIFI";

// Adres serwera Orange Pi PC Plus:
const char* server_ip = "10.160.206.61";
const uint16_t server_port = 8088;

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

// ==========================================
// 3. PINY MIKROFONU I2S (ICS-43434):
// ==========================================
#define I2S_WS  1
#define I2S_SCK 2
#define I2S_SD  42
#define I2S_PORT I2S_NUM_0

WebSocketsClient webSocket;
bool wsConnected = false;

uint8_t* tx_buffer = nullptr;
const size_t MAX_TX_SIZE = 80000;

int32_t raw_samples[256];
uint8_t audio_pkt[1 + 256 * 2];

void webSocketEvent(WStype_t type, uint8_t * payload, size_t length) {
  if (type == WStype_CONNECTED) {
    Serial.println("[WS] Połączono z serwerem Orange Pi!");
    wsConnected = true;
  } else if (type == WStype_DISCONNECTED) {
    Serial.println("[WS] Rozłączono z serwerem...");
    wsConnected = false;
  }
}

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
  config.frame_size = FRAMESIZE_XGA; // 1024x768
  config.pixel_format = PIXFORMAT_JPEG;
  config.grab_mode = CAMERA_GRAB_LATEST;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.jpeg_quality = 10;
  config.fb_count = 2;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Błąd inicjalizacji kamery: 0x%x\n", err);
    return;
  }
  Serial.println("Kamera OV3660 gotowa (XGA 1024x768 @ 20MHz)!");
}

void setupMic() {
  const i2s_config_t i2s_config = {
    .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = 16000,
    .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,
    .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count = 4,
    .dma_buf_len = 256,
    .use_apll = false
  };
  const i2s_pin_config_t pin_config = {
    .bck_io_num = I2S_SCK,
    .ws_io_num = I2S_WS,
    .data_out_num = I2S_PIN_NO_CHANGE,
    .data_in_num = I2S_SD
  };
  i2s_driver_install(I2S_PORT, &i2s_config, 0, NULL);
  i2s_set_pin(I2S_PORT, &pin_config);
  audio_pkt[0] = 0x02;
  Serial.println("Mikrofon I2S ICS-43434 zainicjowany!");
}

void sendAudioChunk() {
  size_t bytes_read = 0;
  i2s_read(I2S_PORT, &raw_samples, sizeof(raw_samples), &bytes_read, 0);
  int samples = bytes_read / 4;
  if (samples > 0) {
    int16_t* pcm16 = (int16_t*)(audio_pkt + 1);
    for (int i = 0; i < samples; i++) {
      int32_t val = raw_samples[i] >> 14;
      if (val > 32767) val = 32767;
      if (val < -32768) val = -32768;
      pcm16[i] = (int16_t)val;
    }
    webSocket.sendBIN(audio_pkt, 1 + samples * 2);
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  tx_buffer = (uint8_t*)ps_malloc(MAX_TX_SIZE);

  setupCamera();
  setupMic();

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(ssid, password);
  Serial.print("Łączenie z WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nPołączono z WiFi!");

  webSocket.begin(server_ip, server_port, "/ws/camera");
  webSocket.onEvent(webSocketEvent);
  webSocket.setReconnectInterval(2000);
}

void loop() {
  webSocket.loop();

  if (wsConnected && tx_buffer != nullptr) {
    camera_fb_t * fb = esp_camera_fb_get();
    if (fb) {
      if (fb->len + 1 < MAX_TX_SIZE) {
        tx_buffer[0] = 0x01;
        memcpy(tx_buffer + 1, fb->buf, fb->len);
        webSocket.sendBIN(tx_buffer, fb->len + 1);
      }
      esp_camera_fb_return(fb);
    }
    sendAudioChunk();
    delay(15);
  }
}
