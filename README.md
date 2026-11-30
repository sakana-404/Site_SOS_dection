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

5. 傳送一筆測試警報：

   ```powershell
   python main.py human --details "區網測試：SOS手勢"
   ```

6. 成功時終端機應回傳 `success: True` 和事件資料；主機網頁的即時情況應在數秒內出現「人員異常」，地圖顯示事件標記。按頂端「通報日誌」可查看歷史資料。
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