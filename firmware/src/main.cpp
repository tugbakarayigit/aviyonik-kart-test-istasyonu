// IMU-01 kart yazılımı (firmware) — ESP32 + MPU-6050/6500 breadboard prototipi
//
// Sanal kartla (kod/sanal_dut.py) AYNI protokolü konuşur; fark yalnızca hattın UDP yerine USB seri olmasıdır:
//   * Telemetri : 10 Hz, 62 baytlık ikili paket (başlık 0xA55A, CRC-16/CCITT-FALSE)
//   * Komut     : ASCII satır, '\n' ile biter      (ör. "WHOAMI\n")
//   * Yanıt     : tek satır JSON, '\n' ile biter    (ör. {"komut":"WHOAMI","durum":"OK","deger":"0x70"})
// İstasyon akışta 0xA55A başlığını arayarak paketleri, '{' ile başlayan satırları da yanıt olarak ayırır.
//
// Bağlantılar (breadboard):
//   GPIO21 = SDA, GPIO22 = SCL  -> MPU modülü
//   GPIO2  = LED (220 Ω ile harici LED + kart üstündeki mavi LED)
//   GPIO4  = 3V3 ölçümü (10k/10k gerilim bölücü, ADC2; Wi-Fi kapalı olduğu için kullanılabilir)

#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
#include <math.h>
#include "protokol.h"

// ---------------------------------------------------------------- Ayarlar
static const char *FIRMWARE = "1.1.2-hil";
static const char *MODEL = "IMU-01";
static const int PIN_LED = 2;
static const int PIN_3V3 = 4;
static const float BOLUCU_ORANI = 2.0f;        // 10k / 10k
static const uint8_t MPU_ADRES = 0x68;         // AD0 = GND
static const uint32_t TELEMETRI_PERIYOT_MS = 100;  // 10 Hz

// Sensör modülü breadboard'a ters (çip aşağı bakacak şekilde) takıldı: X ekseni etrafında 180° dönmüş sayılır.
// Bu yüzden Y ve Z eksenlerinin işareti çevrilir. Modül düz takılırsa üçünü de +1 yapın.
static const float EKSEN_ISARET[3] = {+1.0f, -1.0f, -1.0f};

// MPU kayıtları
enum : uint8_t {
  R_ST_X_GYRO = 0x00, R_ST_X_ACCEL = 0x0D, R_ST_A_6050 = 0x10,
  R_SMPLRT_DIV = 0x19, R_CONFIG = 0x1A, R_GYRO_CONFIG = 0x1B, R_ACCEL_CONFIG = 0x1C, R_ACCEL_CONFIG2 = 0x1D,
  R_ACCEL_XOUT_H = 0x3B, R_PWR_MGMT_1 = 0x6B, R_WHO_AM_I = 0x75,
};

// ---------------------------------------------------------------- Durum
Preferences ayar;
String seri_no;
bool led_acik = false;
uint8_t sensor_kimlik = 0;     // son okunan WHO_AM_I
bool sensor_6500 = false;      // 0x70/0x71/0x73: MPU-6500 ailesi (sıcaklık ve self-test formülü farklı)
uint16_t sira_no = 0;
uint32_t sonraki_telemetri = 0;
uint32_t sonraki_kontrol = 0;
uint32_t ardisik_hata = 0;     // art arda başarısız sensör okuması
uint32_t kurtarma_sayisi = 0;  // I2C hattının kaç kez yeniden başlatıldığı (KIMLIK yanıtında raporlanır)
char komut_tampon[80];
size_t komut_uzunluk = 0;

// ---------------------------------------------------------------- I2C yardımcıları
static const int PIN_SDA = 21, PIN_SCL = 22;

void i2c_baslat() {
  Wire.begin(PIN_SDA, PIN_SCL, 100000);        // breadboard kabloları uzun: 100 kHz güvenli
}

// Bir I2C hatasından sonra ESP32'nin I2C birimi ya da sensör hattı "kilitli" kalabilir (SDA sürekli düşük).
// Kurtarma: I2C birimini kapat, SCL'ye 9 saat darbesi vererek sensörün yarım kalan baytını bitirmesini sağla,
// STOP koşulu üret ve birimi yeniden başlat. Hat gerçekten kopuksa bu işe yaramaz; okumalar hata vermeye devam eder.
void i2c_kurtar() {
  Wire.end();
  pinMode(PIN_SDA, INPUT_PULLUP);
  pinMode(PIN_SCL, OUTPUT_OPEN_DRAIN);
  for (int i = 0; i < 9; i++) {
    digitalWrite(PIN_SCL, LOW);  delayMicroseconds(5);
    digitalWrite(PIN_SCL, HIGH); delayMicroseconds(5);
  }
  pinMode(PIN_SDA, OUTPUT_OPEN_DRAIN);          // STOP: SCL yüksekken SDA düşükten yükseğe
  digitalWrite(PIN_SDA, LOW);  delayMicroseconds(5);
  digitalWrite(PIN_SDA, HIGH); delayMicroseconds(5);
  i2c_baslat();
  kurtarma_sayisi++;
}

// Dönüş: 0 = tamam, 2/3 = NACK, 5 = zaman aşımı, diğer = hata (Arduino Wire kodları)
uint8_t mpu_yaz(uint8_t kayit, uint8_t deger) {
  Wire.beginTransmission(MPU_ADRES);
  Wire.write(kayit);
  Wire.write(deger);
  return Wire.endTransmission();
}

uint8_t mpu_oku(uint8_t kayit, uint8_t *hedef, uint8_t adet) {
  Wire.beginTransmission(MPU_ADRES);
  Wire.write(kayit);
  uint8_t e = Wire.endTransmission(false);
  if (e != 0) return e;
  if (Wire.requestFrom((int)MPU_ADRES, (int)adet) != adet) return 5;
  for (uint8_t i = 0; i < adet; i++) hedef[i] = Wire.read();
  return 0;
}

const char *i2c_hata_adi(uint8_t e) {
  return (e == 5) ? "ZAMAN_ASIMI" : "I2C_NACK";
}

bool kimlik_gecerli(uint8_t w) { return w == 0x68 || w == 0x70 || w == 0x71 || w == 0x73; }

const char *sensor_adi(uint8_t w) {
  switch (w) {
    case 0x68: return "MPU-6050";
    case 0x70: return "MPU-6500";
    case 0x71: return "MPU-9250";
    case 0x73: return "MPU-9255";
    default:   return "BILINMIYOR";
  }
}

// Normal çalışma ayarı: ±2 g, ±250 °/s, ~44 Hz alçak geçiren filtre, 100 Hz örnekleme
bool mpu_baslat() {
  uint8_t w = 0;
  if (mpu_oku(R_WHO_AM_I, &w, 1) != 0) return false;
  sensor_kimlik = w;
  sensor_6500 = (w == 0x70 || w == 0x71 || w == 0x73);
  // Not: yazılımsal reset (0x80) bazı klon sensörleri (WHO_AM_I 0x70) kilitlediği için kullanılmıyor.
  uint8_t e = mpu_yaz(R_PWR_MGMT_1, 0x00);     // uyandır, dahili 8 MHz saat
  delay(10);
  e |= mpu_yaz(R_SMPLRT_DIV, 9);
  e |= mpu_yaz(R_CONFIG, 3);
  e |= mpu_yaz(R_GYRO_CONFIG, 0x00);
  e |= mpu_yaz(R_ACCEL_CONFIG, 0x00);
  if (sensor_6500) e |= mpu_yaz(R_ACCEL_CONFIG2, 0x03);
  return e == 0;
}

struct HamOlcum { int16_t a[3], t, g[3]; };

uint8_t mpu_ham_oku(HamOlcum &h) {
  uint8_t b[14];
  uint8_t e = mpu_oku(R_ACCEL_XOUT_H, b, 14);
  if (e) return e;
  for (int i = 0; i < 3; i++) h.a[i] = (int16_t)(b[2 * i] << 8 | b[2 * i + 1]);
  h.t = (int16_t)(b[6] << 8 | b[7]);
  for (int i = 0; i < 3; i++) h.g[i] = (int16_t)(b[8 + 2 * i] << 8 | b[9 + 2 * i]);
  return 0;
}

// ---------------------------------------------------------------- Ölçümler
float gerilim_3v3() {
  uint32_t toplam = 0;
  for (int i = 0; i < 8; i++) toplam += analogReadMilliVolts(PIN_3V3);
  return toplam / 8.0f / 1000.0f * BOLUCU_ORANI;
}

// ---------------------------------------------------------------- Telemetri
void telemetri_gonder() {
  TelemetriPaketi p;
  p.baslik = PAKET_BASLIK;
  p.versiyon = PAKET_VERSIYON;
  p.tip = PAKET_TIP_TELEMETRI;
  p.sira_no = sira_no++;
  p.zaman_ms = millis();
  p.durum = 0;

  HamOlcum h;
  uint8_t e = mpu_ham_oku(h);
  if (e == 0) {
    p.ax = EKSEN_ISARET[0] * h.a[0] / 16384.0f;
    p.ay = EKSEN_ISARET[1] * h.a[1] / 16384.0f;
    p.az = EKSEN_ISARET[2] * h.a[2] / 16384.0f;
    p.gx = EKSEN_ISARET[0] * h.g[0] / 131.0f;
    p.gy = EKSEN_ISARET[1] * h.g[1] / 131.0f;
    p.gz = EKSEN_ISARET[2] * h.g[2] / 131.0f;
    p.sicaklik = sensor_6500 ? h.t / 333.87f + 21.0f : h.t / 340.0f + 36.53f;
    p.roll = atan2f(p.ay, p.az) * 180.0f / PI;
    p.pitch = atan2f(-p.ax, hypotf(p.ay, p.az)) * 180.0f / PI;
    p.durum |= DURUM_SENSOR_OK;
    ardisik_hata = 0;
  } else {
    ardisik_hata++;
    p.ax = p.ay = p.az = p.gx = p.gy = p.gz = p.roll = p.pitch = p.sicaklik = NAN;
    p.durum |= (e == 5) ? DURUM_SENSOR_ZAMAN_ASIMI : DURUM_I2C_HATA;
  }
  p.v5 = NAN;                 // prototipte 5 V ölçüm hattı yok (multimetreyle elle ölçülür)
  p.v3v3 = gerilim_3v3();
  p.akim = NAN;               // prototipte akım sensörü yok (multimetreyle elle ölçülür)
  if (led_acik) p.durum |= DURUM_LED;

  p.crc = crc16_ccitt((const uint8_t *)&p, sizeof(p) - 2);
  Serial.write((const uint8_t *)&p, sizeof(p));
}

// Sensör takılıp çıkarılırsa ya da beslemesi gidip gelirse uyku modunda açılır; saniyede bir kontrol edip yeniden ayarla.
// Okumalar hata veriyorsa I2C hattını kurtarmayı dener (her hata yine telemetride I2C_HATA/ZAMAN_ASIMI olarak görünür).
void sensor_kontrol() {
  if (ardisik_hata > 0) {
    i2c_kurtar();
    mpu_baslat();
    return;
  }
  uint8_t pwr;
  if (mpu_oku(R_PWR_MGMT_1, &pwr, 1) == 0 && (pwr & 0x40)) mpu_baslat();
}

// ---------------------------------------------------------------- Self-test
// Self-test açıkken ve kapalıyken ortalama alınır; farkın fabrika değerinden yüzde sapması hesaplanır.
bool ortalama_al(int n, float a[3], float g[3]) {
  double sa[3] = {0}, sg[3] = {0};
  for (int k = 0; k < n; k++) {
    HamOlcum h;
    if (mpu_ham_oku(h)) return false;
    for (int i = 0; i < 3; i++) { sa[i] += h.a[i]; sg[i] += h.g[i]; }
    delay(2);
  }
  for (int i = 0; i < 3; i++) { a[i] = sa[i] / n; g[i] = sg[i] / n; }
  return true;
}

// sonuc: ax, ay, az, gx, gy, gz yüzde sapmaları. Dönüş: hata adı ya da nullptr
const char *selftest_yap(float sonuc[6]) {
  float a0[3], g0[3], a1[3], g1[3], ft[6];
  uint8_t st[6];
  bool ok = true;

  if (sensor_6500) {
    // MPU-6500: ±2 g, ±250 °/s; fabrika değeri = 2620 * 1.01^(kod-1)
    mpu_yaz(R_CONFIG, 2); mpu_yaz(R_SMPLRT_DIV, 0); mpu_yaz(R_ACCEL_CONFIG2, 2);
    mpu_yaz(R_GYRO_CONFIG, 0x00); mpu_yaz(R_ACCEL_CONFIG, 0x00);
    if (mpu_oku(R_ST_X_ACCEL, st, 3) || mpu_oku(R_ST_X_GYRO, st + 3, 3)) ok = false;
    for (int i = 0; i < 6; i++) ft[i] = st[i] ? 2620.0f * powf(1.01f, st[i] - 1) : 0;
  } else {
    // MPU-6050: test sırasında ivme ±8 g; fabrika değerleri kayıt haritası Rev 4.2 formülleriyle
    uint8_t r[4];
    mpu_yaz(R_GYRO_CONFIG, 0x00); mpu_yaz(R_ACCEL_CONFIG, 0x10);
    if (mpu_oku(R_ST_X_ACCEL, r, 4)) ok = false;
    st[0] = ((r[0] >> 3) & 0x1C) | ((r[3] >> 4) & 0x03);
    st[1] = ((r[1] >> 3) & 0x1C) | ((r[3] >> 2) & 0x03);
    st[2] = ((r[2] >> 3) & 0x1C) | (r[3] & 0x03);
    for (int i = 0; i < 3; i++) st[3 + i] = r[i] & 0x1F;
    for (int i = 0; i < 3; i++)
      ft[i] = st[i] ? 4096.0f * 0.34f * powf(0.92f / 0.34f, (st[i] - 1) / 30.0f) : 0;
    for (int i = 0; i < 3; i++)
      ft[3 + i] = st[3 + i] ? 25.0f * 131.0f * powf(1.046f, st[3 + i] - 1) * (i == 1 ? -1 : 1) : 0;
  }
  if (!ok) { mpu_baslat(); return "I2C_NACK"; }
  for (int i = 0; i < 6; i++) if (ft[i] == 0) { mpu_baslat(); return "FABRIKA_DEGERI_YOK"; }

  delay(50);
  ok = ortalama_al(100, a0, g0);
  mpu_yaz(R_GYRO_CONFIG, 0xE0);
  mpu_yaz(R_ACCEL_CONFIG, sensor_6500 ? 0xE0 : 0xF0);
  delay(50);
  ok = ok && ortalama_al(100, a1, g1);
  mpu_baslat();                                // normal ayara dön
  if (!ok) return "I2C_NACK";

  for (int i = 0; i < 3; i++) {
    float str_a = a1[i] - a0[i], str_g = g1[i] - g0[i];
    if (sensor_6500) { str_a = fabsf(str_a); str_g = fabsf(str_g); }
    sonuc[i] = 100.0f * (str_a - ft[i]) / ft[i];
    sonuc[3 + i] = 100.0f * (str_g - ft[3 + i]) / ft[3 + i];
  }
  return nullptr;
}

// ---------------------------------------------------------------- Komutlar
void yanit(const char *komut, const char *govde) {
  Serial.printf("{\"komut\":\"%s\",%s}\n", komut, govde);
}

void hata(const char *komut, const char *ad) {
  char b[64];
  snprintf(b, sizeof(b), "\"durum\":\"HATA\",\"hata\":\"%s\"", ad);
  yanit(komut, b);
}

bool seri_formati_dogru(const String &s) {
  if (s.length() != 13 || !s.startsWith("IMU-") || s[8] != '-') return false;
  for (int i : {4, 5, 6, 7, 9, 10, 11, 12}) if (!isDigit(s[i])) return false;
  return true;
}

void komut_isle(char *satir) {
  for (char *c = satir; *c; c++) *c = toupper(*c);
  char *k = strtok(satir, " \t");
  char *arg = strtok(nullptr, " \t");
  if (!k) return;
  char b[320];

  if (!strcmp(k, "PING")) {
    yanit(k, "\"durum\":\"OK\"");
  } else if (!strcmp(k, "KIMLIK")) {
    snprintf(b, sizeof(b), "\"durum\":\"OK\",\"model\":\"%s\",\"seri_no\":\"%s\",\"firmware\":\"%s\","
             "\"i2c_kurtarma\":%lu", MODEL, seri_no.c_str(), FIRMWARE, (unsigned long)kurtarma_sayisi);
    yanit(k, b);
  } else if (!strcmp(k, "SERI_YAZ")) {       // üretimde bir kez: kartın seri numarasını kalıcı belleğe yazar
    String s = arg ? String(arg) : String();
    if (!seri_formati_dogru(s)) { hata(k, "GECERSIZ_SERI"); return; }
    ayar.putString("seri", s);
    seri_no = s;
    snprintf(b, sizeof(b), "\"durum\":\"OK\",\"seri_no\":\"%s\"", s.c_str());
    yanit(k, b);
  } else if (!strcmp(k, "WHOAMI")) {
    uint8_t w;
    uint8_t e = mpu_oku(R_WHO_AM_I, &w, 1);
    if (e) { hata(k, i2c_hata_adi(e)); return; }
    sensor_kimlik = w;
    snprintf(b, sizeof(b), "\"durum\":\"OK\",\"deger\":\"0x%02X\",\"sensor\":\"%s\"", w, sensor_adi(w));
    yanit(k, b);
  } else if (!strcmp(k, "I2C_TANI")) {
    // 1) Hat seviyeleri: I2C birimi kapalıyken SDA/SCL okunur. 0 ise hat bir şey tarafından aşağı çekiliyor.
    Wire.end();
    pinMode(PIN_SDA, INPUT_PULLUP);
    pinMode(PIN_SCL, INPUT_PULLUP);
    delay(2);
    int sda = digitalRead(PIN_SDA), scl = digitalRead(PIN_SCL);
    // 2) Hattı kurtar ve 0x08-0x77 arası adresleri tara
    i2c_kurtar();
    char bulunan[96] = "";
    int n = 0;
    for (uint8_t a = 0x08; a < 0x78; a++) {
      Wire.beginTransmission(a);
      if (Wire.endTransmission() == 0 && n < 8) {
        snprintf(bulunan + strlen(bulunan), sizeof(bulunan) - strlen(bulunan), "%s\"0x%02X\"", n ? "," : "", a);
        n++;
      }
    }
    uint8_t w = 0, pwr = 0;
    uint8_t ew = mpu_oku(R_WHO_AM_I, &w, 1);
    uint8_t ep = mpu_oku(R_PWR_MGMT_1, &pwr, 1);
    snprintf(b, sizeof(b),
             "\"durum\":\"OK\",\"sda\":%d,\"scl\":%d,\"adresler\":[%s],\"whoami_kod\":%u,"
             "\"whoami\":\"0x%02X\",\"pwr_kod\":%u,\"pwr_mgmt_1\":\"0x%02X\"",
             sda, scl, bulunan, ew, w, ep, pwr);
    yanit(k, b);
    if (ew == 0) mpu_baslat();
  } else if (!strcmp(k, "SELFTEST")) {
    float s[6];
    const char *e = selftest_yap(s);
    if (e) { hata(k, e); return; }
    snprintf(b, sizeof(b),
             "\"durum\":\"OK\",\"sensor\":\"%s\",\"sapma_yuzde\":{\"ax\":%.2f,\"ay\":%.2f,\"az\":%.2f,"
             "\"gx\":%.2f,\"gy\":%.2f,\"gz\":%.2f}",
             sensor_adi(sensor_kimlik), s[0], s[1], s[2], s[3], s[4], s[5]);
    yanit(k, b);
  } else if (!strcmp(k, "LED_ON") || !strcmp(k, "LED_OFF")) {
    led_acik = !strcmp(k, "LED_ON");
    digitalWrite(PIN_LED, led_acik ? HIGH : LOW);
    snprintf(b, sizeof(b), "\"durum\":\"OK\",\"led\":%s", led_acik ? "true" : "false");
    yanit(k, b);
  } else if (!strcmp(k, "RESET")) {
    yanit(k, "\"durum\":\"OK\"");
    Serial.flush();
    delay(20);
    ESP.restart();
  } else if (!strcmp(k, "OLC_GERILIM")) {
    // Kart üstünde yalnızca 3V3 (TP2) ölçülebiliyor; diğer test noktaları multimetreyle elle ölçülür.
    if (arg && !strcmp(arg, "TP2")) {
      snprintf(b, sizeof(b), "\"durum\":\"OK\",\"tp\":\"TP2\",\"gerilim_v\":%.4f,\"kaynak\":\"ADC\"", gerilim_3v3());
      yanit(k, b);
    } else {
      hata(k, "DESTEKLENMIYOR");
    }
  } else if (!strcmp(k, "OLC_DIRENC") || !strcmp(k, "OLC_AKIM") || !strcmp(k, "SIM_ARIZA")) {
    hata(k, "DESTEKLENMIYOR");               // bunlar sanal karta özgü; gerçek kartta ölçü aletiyle yapılır
  } else {
    hata(k, "BILINMEYEN_KOMUT");
  }
}

void seri_dinle() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (komut_uzunluk) {
        komut_tampon[komut_uzunluk] = 0;
        komut_isle(komut_tampon);
        komut_uzunluk = 0;
      }
    } else if (komut_uzunluk < sizeof(komut_tampon) - 1 && isPrintable(c)) {
      komut_tampon[komut_uzunluk++] = c;
    }
  }
}

// ---------------------------------------------------------------- Ana program
void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  analogSetPinAttenuation(PIN_3V3, ADC_11db);
  i2c_baslat();

  ayar.begin("imu01", false);
  seri_no = ayar.getString("seri", "PROGRAMLANMADI");

  mpu_baslat();
  Serial.printf("\n{\"olay\":\"ACILIS\",\"model\":\"%s\",\"firmware\":\"%s\"}\n", MODEL, FIRMWARE);
  sonraki_telemetri = millis();
  sonraki_kontrol = millis() + 1000;
}

void loop() {
  seri_dinle();
  uint32_t simdi = millis();
  if ((int32_t)(simdi - sonraki_telemetri) >= 0) {
    telemetri_gonder();
    sonraki_telemetri += TELEMETRI_PERIYOT_MS;
    if ((int32_t)(simdi - sonraki_telemetri) > 1000) sonraki_telemetri = simdi + TELEMETRI_PERIYOT_MS;
  }
  if ((int32_t)(simdi - sonraki_kontrol) >= 0) {
    sensor_kontrol();
    sonraki_kontrol = simdi + 1000;
  }
}
