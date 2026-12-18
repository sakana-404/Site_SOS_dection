#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_BMP280.h>
#include <math.h>

Adafruit_MPU6050 mpu;
Adafruit_BMP280 bmp;

constexpr int SDA_PIN = 21;
constexpr int SCL_PIN = 22;
constexpr int BUZZER_PIN = 25;
constexpr unsigned int BUZZER_HZ = 2048;
constexpr bool TEST_BUZZER_ON_BOOT = false;

constexpr float GRAVITY = 9.80665f;
constexpr float LOW_G = 0.50f;
constexpr float IMPACT_G = 2.50f;
constexpr float PUSH_OFF_G = 1.60f;
constexpr float MIN_DROP_M = 0.60f;

constexpr uint32_t IMU_MS = 10;
constexpr uint32_t PRESSURE_MS = 100;
constexpr uint32_t LOG_MS = 2000;
constexpr uint32_t LOW_G_MS = 40;
constexpr uint32_t PUSH_OFF_WINDOW_MS = 180;
constexpr uint32_t IMPACT_TIMEOUT_MS = 750;
constexpr uint32_t POST_START_MS = 500;
constexpr uint32_t POST_END_MS = 1400;

constexpr uint32_t LONG_TONE_MS = 3000;
constexpr uint32_t FALLING_HALF_PERIOD_MS = 250;
constexpr uint32_t IMPACT_HALF_PERIOD_MS = 80;
constexpr uint32_t IMPACT_BEEP_COUNT = 6;

// 每 100 ms 存一筆，31 筆涵蓋約 3 秒。
constexpr size_t HISTORY_SIZE = 31;
float pressureHistory[HISTORY_SIZE] = {};
size_t nextPressure = 0;
size_t pressureCount = 0;

enum class State {
  Watching,
  WaitingForImpact,
  CheckingAfterImpact
};

enum class AlarmPattern {
  Off,
  LongTone,
  Falling,
  Impact
};

State state = State::Watching;
AlarmPattern alarmPattern = AlarmPattern::Off;

uint32_t lastImuMs = 0;
uint32_t lastPressureMs = 0;
uint32_t lastLogMs = 0;
uint32_t lowSinceMs = 0;
uint32_t lastLowGMs = 0;
uint32_t impactMs = 0;
uint32_t lastPushOffMs = 0;
uint32_t alarmStartedMs = 0;

bool lowActive = false;
bool pushOffSeen = false;
bool pushOffBeforeLowG = false;
bool buzzerOn = false;

float accelG = 0.0f;
float latestPa = NAN;
float pressureBefore = NAN;
float impactPeakG = 0.0f;
float postPressureSum = 0.0f;

unsigned int postPressureCount = 0;
unsigned int postImuCount = 0;
unsigned int quietCount = 0;

void setAlarmPattern(AlarmPattern pattern, uint32_t now) {
  alarmPattern = pattern;
  alarmStartedMs = now;
}

void updateBuzzer(uint32_t now) {
  const uint32_t elapsed = now - alarmStartedMs;
  bool shouldSound = false;

  switch (alarmPattern) {
    case AlarmPattern::Off:
      break;

    case AlarmPattern::LongTone:
      shouldSound = elapsed < LONG_TONE_MS;
      break;

    case AlarmPattern::Falling:
      shouldSound =
          elapsed % (2 * FALLING_HALF_PERIOD_MS) < FALLING_HALF_PERIOD_MS;
      break;

    case AlarmPattern::Impact: {
      // 第一段先靜音，讓撞擊聲和前面的長音聽得出差別。
      const uint32_t halfPeriod = elapsed / IMPACT_HALF_PERIOD_MS;

      if (halfPeriod >= 2 * IMPACT_BEEP_COUNT) {
        setAlarmPattern(AlarmPattern::Off, now);
      } else {
        shouldSound = halfPeriod % 2 == 1;
      }
      break;
    }
  }

  // 只有在需要開聲或停聲時才呼叫 tone / noTone。
  if (shouldSound == buzzerOn) {
    return;
  }

  buzzerOn = shouldSound;
  if (buzzerOn) {
    tone(BUZZER_PIN, BUZZER_HZ);
  } else {
    noTone(BUZZER_PIN);
  }
}

// 氣壓上升時回傳正值，表示估計下降的距離。
float estimatedDrop(float beforePa, float afterPa) {
  return 44330.0f * (1.0f - powf(beforePa / afterPa, 0.1903f));
}

float preEventPressure() {
  if (pressureCount < 8) {
    return NAN;
  }

  float sum = 0.0f;
  for (size_t age = 3; age <= 7; ++age) {
    const size_t index =
        (nextPressure + HISTORY_SIZE - 1 - age) % HISTORY_SIZE;
    sum += pressureHistory[index];
  }

  return sum / 5.0f;
}

void stopWithError(const char *message) {
  while (true) {
    Serial.println(message);
    delay(1000);
  }
}

void samplePressure(uint32_t now) {
  const float pressurePa = bmp.readPressure();
  if (!isfinite(pressurePa) || pressurePa <= 0.0f) {
    return;
  }

  latestPa = pressurePa;
  pressureHistory[nextPressure] = pressurePa;
  nextPressure = (nextPressure + 1) % HISTORY_SIZE;
  if (pressureCount < HISTORY_SIZE) {
    ++pressureCount;
  }

  const uint32_t elapsed = now - impactMs;
  if (state == State::CheckingAfterImpact &&
      elapsed >= POST_START_MS && elapsed <= POST_END_MS) {
    postPressureSum += pressurePa;
    ++postPressureCount;
  }
}

void reportImpact() {
  const bool pressureOk =
      isfinite(pressureBefore) && postPressureCount >= 5;
  const float afterPa =
      pressureOk ? postPressureSum / postPressureCount : NAN;
  const float dropM =
      pressureOk ? estimatedDrop(pressureBefore, afterPa) : NAN;
  const float quietRatio = postImuCount > 0
      ? static_cast<float>(quietCount) / postImuCount
      : 0.0f;

  const bool fallCandidate =
      pressureOk && dropM >= MIN_DROP_M && quietRatio >= 0.80f;

  Serial.printf(
      "墜落警報 | 撞擊後確認資料｜後續門檻：%s｜撞擊峰值：%.2f g｜"
      "氣壓差：%+.2f Pa｜估計下降：%+.2f m｜靜止比例：%.0f%%\n",
      fallCandidate ? "符合" : "未達標",
      impactPeakG, afterPa - pressureBefore, dropM, quietRatio * 100.0f);
}

void sampleMotion(uint32_t now) {
  sensors_event_t accel, gyro, temperature;
  mpu.getEvent(&accel, &gyro, &temperature);

  const float ax = accel.acceleration.x;
  const float ay = accel.acceleration.y;
  const float az = accel.acceleration.z;
  accelG = sqrtf(ax * ax + ay * ay + az * az) / GRAVITY;

  switch (state) {
    case State::Watching:
      if (pushOffSeen && now - lastPushOffMs > PUSH_OFF_WINDOW_MS) {
        pushOffSeen = false;
      }

      if (accelG >= PUSH_OFF_G) {
        lastPushOffMs = now;
        pushOffSeen = true;
      }

      if (accelG >= LOW_G) {
        lowActive = false;
      } else if (!lowActive) {
        lowActive = true;
        lowSinceMs = now;
        pushOffBeforeLowG = pushOffSeen &&
                           now - lastPushOffMs <= PUSH_OFF_WINDOW_MS;
      } else if (now - lowSinceMs >= LOW_G_MS) {
        pressureBefore = preEventPressure();
        lastLowGMs = now;
        state = State::WaitingForImpact;

        if (pushOffBeforeLowG) {
          Serial.println("偵測到失重｜疑似起跳，這次保持安靜");
        } else {
          setAlarmPattern(AlarmPattern::LongTone, now);
          updateBuzzer(now);
          Serial.printf("墜落警報｜合加速度：%.2f g｜開始長音\n", accelG);
        }
      }
      break;

    case State::WaitingForImpact:
      if (accelG < LOW_G) {
        lastLowGMs = now;
      }

      if (accelG >= IMPACT_G) {
        if (!pushOffBeforeLowG) {
          setAlarmPattern(AlarmPattern::Impact, now);
          updateBuzzer(now);
        }

        impactMs = now;
        impactPeakG = accelG;
        postPressureSum = 0.0f;
        postPressureCount = 0;
        postImuCount = 0;
        quietCount = 0;
        state = State::CheckingAfterImpact;

        Serial.printf("偵測到撞擊｜合加速度：%.2f g\n", accelG);
        Serial.printf("墜落警報 | 失重後撞擊達門檻：%.2f g\n", accelG);
      } else if (now - lastLowGMs >= IMPACT_TIMEOUT_MS) {
        setAlarmPattern(AlarmPattern::Off, now);
        lowActive = false;
        state = State::Watching;
        Serial.println("失重已結束｜等待時間內未偵測到撞擊");
      } else if (alarmPattern == AlarmPattern::LongTone &&
                 now - alarmStartedMs >= LONG_TONE_MS &&
                 accelG < LOW_G) {
        setAlarmPattern(AlarmPattern::Falling, now);
        Serial.println("持續失重｜切換成間斷聲");
      }
      break;

    case State::CheckingAfterImpact: {
      impactPeakG = fmaxf(impactPeakG, accelG);
      const uint32_t elapsed = now - impactMs;

      if (elapsed >= POST_START_MS && elapsed <= POST_END_MS) {
        ++postImuCount;

        const float gx = gyro.gyro.x;
        const float gy = gyro.gyro.y;
        const float gz = gyro.gyro.z;
        const float rotation = sqrtf(gx * gx + gy * gy + gz * gz);

        if (fabsf(accelG - 1.0f) < 0.15f && rotation < 0.5f) {
          ++quietCount;
        }
      }

      if (elapsed >= POST_END_MS) {
        reportImpact();
        lowActive = false;
        state = State::Watching;
      }
      break;
    }
  }
}

void setup() {
  Serial.begin(115200);

  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  if (TEST_BUZZER_ON_BOOT) {
    tone(BUZZER_PIN, BUZZER_HZ, 300);
  }

  Wire.begin(SDA_PIN, SCL_PIN);

  if (!mpu.begin(0x68, &Wire) && !mpu.begin(0x69, &Wire)) {
    stopWithError("找不到 MPU6050，請檢查接線");
  }

  if (!bmp.begin(0x76) && !bmp.begin(0x77)) {
    stopWithError("找不到 BMP280，請檢查接線");
  }

  mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
  mpu.setFilterBandwidth(MPU6050_BAND_44_HZ);

  bmp.setSampling(Adafruit_BMP280::MODE_NORMAL,
                  Adafruit_BMP280::SAMPLING_X2,
                  Adafruit_BMP280::SAMPLING_X4,
                  Adafruit_BMP280::FILTER_OFF,
                  Adafruit_BMP280::STANDBY_MS_1);

  Serial.println("MPU6050、BMP280 與蜂鳴器已就緒");
}

void loop() {
  const uint32_t now = millis();

  if (now - lastPressureMs >= PRESSURE_MS) {
    lastPressureMs = now;
    samplePressure(now);
  }

  if (now - lastImuMs >= IMU_MS) {
    lastImuMs = now;
    sampleMotion(now);
  }

  updateBuzzer(now);

  if (now - lastLogMs >= LOG_MS && isfinite(latestPa)) {
    lastLogMs = now;

    const float heightChange = pressureCount == HISTORY_SIZE
        ? -estimatedDrop(pressureHistory[nextPressure], latestPa)
        : NAN;

    Serial.printf(
        "即時數據｜開機後：%lu ms｜合加速度：%.2f g｜"
        "氣壓：%.2f Pa｜近 3 秒高度變化：%+.2f m\n",
        static_cast<unsigned long>(now),
        accelG, latestPa, heightChange);
  }
}