# 工地 SOS 手勢辨識系統

## 主機後端啟動

1. 安裝套件：
   ```powershell
   cd backend
   python -m pip install -r requirements.txt
   ```
2. 匯入 MySQL：
   ```powershell
   mysql -u root -p < database/data.sql
   ```
3. 修改 `backend/.env` 的資料庫、LINE 與 HTTPS 設定。
4. 啟動：
   ```powershell
   python run.py
   ```
5. 開啟 `https://主機IP:5000/`；沒有憑證時會使用 HTTP。

## 資料庫

- `cameras`：攝影機基本資訊、座標與 16 字元驗證金鑰
- `event_records`：歷史通報、座標、類型、處理狀態與詳細資訊

詳見 `docs/api_spec.md`。

## 本地 MySQL 連線設定

本機 MySQL 的連線參數請填寫在 `backend/.env`：

```text
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=你的MySQL密碼
DB_NAME=site_sos
```

- `DB_HOST`：本機通常是 `127.0.0.1`；若 MySQL 在另一台電腦，填該電腦區網 IP。
- `DB_PORT`：預設為 `3306`。
- `DB_USER`：MySQL 帳號。
- `DB_PASSWORD`：對應帳號密碼。
- `DB_NAME`：匯入 `database/data.sql` 後建立的資料庫名稱。

連線設定由 `backend/config.py` 讀取並傳給 `backend/app/models.py`。

## Edge 端區網警報測試

主機與 Edge 裝置連到同一個手機熱點時，在主機 PowerShell 查詢 Wi-Fi IPv4：

```powershell
Get-NetIPAddress -AddressFamily IPv4 |
  Where-Object { $_.InterfaceAlias -match 'Wi-Fi|WLAN' -and $_.IPAddress -notlike '169.254.*' } |
  Select-Object InterfaceAlias,IPAddress
```

目前查詢到本工作環境的 Wi-Fi IPv4 是 `10.180.144.160`。熱點重新連線後 IP 可能改變，請以主機當下查到的位址為準。

Edge 電腦的 `edge/.env` 設定如下，將 `SOS_HOST` 換成主機當下的 Wi-Fi IPv4：

```text
SOS_HOST=10.180.144.160
SOS_PORT=5000
SOS_USE_HTTPS=false
SOS_VERIFY_TLS=false
DEVICE_ID=CAM-TEST-001
VERIFICATION_KEY=TESTKEY000000001
```

完整測試流程：

1. 主機與 Edge 電腦連接同一個手機熱點。
2. 啟動 MySQL，確認 `backend/.env` 的 DB 連線資料正確，並已匯入 `backend/database/data.sql`。
3. 主機進入 `backend` 目錄執行 `python run.py`。目前空憑證會啟動 HTTP；確認輸出有 `Running on all addresses (0.0.0.0)`。
4. Edge 電腦進入 `edge` 目錄執行以下命令，先安裝套件並測試連線：

   ```powershell
   python -m pip install -r requirements.txt
   python main.py health
   ```

   回傳 `success: True` 代表 Edge 電腦能連到後端。也可在 Edge 電腦使用 `Test-NetConnection 10.180.144.160 -Port 5000` 測 TCP 連線。

5. 在 Edge 的 `edge` 目錄，分別執行以下三個 CMD/PowerShell 指令，測試三種異常事件是否能送到主機：

   ```powershell
   python main.py human --details "CMD測試：人員異常 SOS 手勢"
   python main.py environment --details "CMD測試：環境異常"
   python main.py fall --details "CMD測試：人員墜落"
   ```

   這些指令會直接建立測試通報，不會啟動攝影機辨識或等待 ESP32 感測；每次成功時終端機應回傳 `success: true` 與事件資料。主機網頁左側會顯示未完成事件、地圖依事件狀態更新，已處理事件可在頂端「通報日誌」查看。環境異常的手動送測指令只測試 API 傳輸，不會播放 MP3；音效只在環境手勢辨識實際觸發時播放。

6. 若需測試實際人員與環境手勢辨識，使用共用攝影機的模式：

   ```powershell
   python main.py detect-both --source 0
   ```

   若需測試實際 ESP32 墜落感測，先以 USB 將 ESP32 連接 Edge，並使用裝置管理員確認 COM 埠：

   ```powershell
   python main.py detect-fall --port COM3
   ```

   將 `COM3` 換成實際埠號。實際辨識與 ESP32 測試會等待感測條件成立才送出警報；按 `Q` 或 `Esc` 結束手勢辨識，按 `Ctrl+C` 結束 ESP32 監聽。

7. 在 MySQL 確認資料已寫入：

   ```sql
   USE site_sos;
   SELECT event_id, reported_at, camera_id, latitude, longitude, event_type, event_status, details
   FROM event_records
   ORDER BY event_id DESC
   LIMIT 5;
   ```

若 TCP 測試失敗，確認主機 Windows 防火牆允許 TCP 5000 入站，且手機熱點沒有啟用裝置隔離。TCP 可連線但 `health` 失敗時，檢查後端是否持續執行及 IP 是否正確。Health 成功但警報回傳失敗時，檢查主機後端錯誤訊息、MySQL 狀態，以及資料庫 `cameras` 表的攝影機編號和驗證金鑰。HTTP 適合同一可信任熱點測試；正式部署應設定 HTTPS 憑證。

## Edge 姿勢辨識與主機通報

在 Edge 端的 `edge` 目錄安裝 `requirements.txt` 後，先確認 `.env` 中 `SOS_HOST`、`DEVICE_ID` 與 `VERIFICATION_KEY` 設定正確。啟動主機後端與 MySQL，再執行辨識程序：

```powershell
# 同時執行人員 SOS 與環境異常辨識，共用同一個攝影機和 YOLO 推論
python main.py detect-both --source 0

# 如需單獨執行，也可選擇其中一種辨識器
python main.py detect-human --source 0
python main.py detect-environment
```

`detect-both` 只開啟一次攝影機，將每個影格交由同一個 YOLO 姿勢模型推論，再分別套用人員異常與環境異常原有的判斷條件；原有門檻與狀態機不變。若同一台攝影機同時觸發兩種事件，兩種事件會分別傳送。按 `Q` 或 `Esc` 結束。主機收到告警後，Edge 終端機會印出主機回傳的 JSON 結果。

環境異常警報確認後，Edge 筆電會播放 `edge/co-detector-hallway-pulse.mp3`，同時傳送事件至主機。音檔需與 Edge 程式檔案放在同一個 `edge` 資料夾；播放由 `pygame` 提供，安裝 Edge 套件時會一併安裝。若音效裝置不可用，終端機會顯示播放錯誤，但仍會繼續送出主機警報。

### ESP32 墜落警報轉送

將 ESP32 以 USB 連接 Edge 電腦，在 Windows「裝置管理員 > 連接埠 (COM 和 LPT)」查出對應的序列埠（例如 `COM3`）。ESP32 程式使用 `Serial.begin(115200)`，因此預設鮑率為 `115200`。安裝 `requirements.txt` 後啟動：

```powershell
python main.py detect-fall --port COM3
```

程式只在 ESP32 輸出以「疑似墜落」開頭的確認結果時，才呼叫墜落事件 API；失重預警、一般撞擊或未達墜落條件的訊息不會被當成警報。傳送內容在 `details` 前加上 `[YYYY-MM-DD HH:MM:SS]` 本機時間戳，並附上 ESP32 的原始確認訊息。按 `Ctrl+C` 停止監聽。

墜落事件使用與其他 Edge 警報相同的 JSON 傳輸格式：

```http
POST /api/edge/fall
X-Camera-ID: CAM-TEST-001
X-Verification-Key: <16字元驗證金鑰>
Content-Type: application/json
```

```json
{
  "details": "[2026-12-13 16:24:14] 疑似墜落｜撞擊峰值：3.10 g｜氣壓差：+12.00 Pa｜估計下降：+0.80 m｜靜止比例：90%"
}
```

ESP32 的 USB 序列連線需由此監聽程式獨占；不要同時開啟 Arduino Serial Monitor，否則它可能占用 COM 埠。

### HC-SR501 USB 到主機連線測試

使用此測試確認「PIR 感測器 → ESP32 USB 序列埠 → Edge 筆電 → 主機 API」整條資料路徑。原本提供的 PIR 範例只控制蜂鳴器，沒有序列埠輸出；請先在 Arduino IDE 開啟 `esp32/pir_usb_test.ino`，選擇 ESP32 開發板與正確連接埠，燒錄到 ESP32。此測試 sketch 保留 GPIO16 蜂鳴器及 GPIO17 HC-SR501 輸入，並在 PIR 訊號由 LOW 變 HIGH 時只輸出一行 `PIR_USB_TEST_MOTION`。

1. 確認主機 Flask、MySQL 正在執行；Edge 的 `.env` 主機 IP、`DEVICE_ID` 與 `VERIFICATION_KEY` 已設定正確。
2. ESP32 USB 連接 Edge 筆電。關閉 Arduino Serial Monitor，避免 COM 埠被占用；HC-SR501 上電後先等模組穩定。
3. 在 Edge 的 `edge` 目錄執行：

   ```powershell
   python -m pip install -r requirements.txt
   python main.py health
   python main.py test-pir --port COM5
   ```

4. 在 HC-SR501 前移動觸發感測。蜂鳴器響起時，Edge CMD 應收到主機回傳的 JSON，主機網頁左側應出現一筆「人員異常」測試通報，歷史日誌及資料庫亦會新增紀錄。按 `Ctrl+C` 停止監聽。

此測試會將每個 PIR 上升沿記錄成「人員異常」事件，以驗證通訊流程；它不是跌倒判斷。若 LINE Bot 已設定，測試事件也會觸發 LINE 通知，請先確認可以接受測試通知。請將 `COM5` 換成裝置管理員顯示的實際 COM 埠。

### 傳輸格式

使用 HTTPS/HTTP POST、`Content-Type: application/json`，攝影機編號及驗證金鑰放在 Header；事件類型由 API 路徑決定。

人員異常手勢：

```http
POST /api/edge/human
X-Camera-ID: CAM-TEST-001
X-Verification-Key: <16字元驗證金鑰>
Content-Type: application/json
```

```json
{
  "details": "[2026-12-01 04:00:00] 人員異常"
}
```

環境異常手勢：

```http
POST /api/edge/environment
X-Camera-ID: CAM-TEST-001
X-Verification-Key: <16字元驗證金鑰>
Content-Type: application/json
```

```json
{
  "details": "[2026-12-01 04:00:00] 環境有問題"
}
```

成功時主機回傳 HTTP 201，JSON 結構如下：

```json
{
  "success": true,
  "event": {
    "event_id": 123,
    "camera_id": "CAM-TEST-001",
    "latitude": 24.1817778,
    "longitude": 120.6465278,
    "event_type": "環境異常",
    "event_status": "已通報",
    "details": "[2026-12-01 04:00:00] 環境有問題"
  }
}
```

事件座標取自 MySQL `cameras` 表中該攝影機的座標；通報時間由主機建立。辨識事件傳送由 `sender.py` 封裝 JSON 並送至後端，API 欄位及路徑詳見 `docs/api_spec.md`。

環境異常與人員異常均會在 `details` 中附上 `[YYYY-MM-DD HH:MM:SS]` 本機時間戳。地圖若同一攝影機有多筆事件，只顯示優先級最高的一筆：已通報（紅色）> 處理中（黃色）> 處理完畢；處理完畢事件不建立地圖事件標記，但攝影機本身的藍色位置標記仍保留。

音效來源 : https://www.casper.tw/sound-effects/zh-tw/alerts/#co-detector-four-beeps