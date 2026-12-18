# 工地 SOS API 規格

## 通用規則

- 傳輸格式：`application/json`
- 認證：Header 可使用 `X-Camera-ID` 與 `X-Verification-Key`
- 或在 JSON 放入 `camera_id` 與 `verification_key`
- 驗證金鑰必須是 16 個英數字元
- 時間格式：ISO 8601，例如 `2026-11-23T01:30:00`
- 座標不存在時，使用攝影機資料表的座標

## 1. 環境異常

```http
POST /api/edge/environment
X-Camera-ID: CAM-TEST-001
X-Verification-Key: TESTKEY000000001
Content-Type: application/json
```

```json
{
  "latitude": 25.033,
  "longitude": 121.5654,
  "reported_at": "2026-11-23T01:30:00",
  "details": "偵測到煙霧"
}
```

成功回應：HTTP 201。

## 4. 連線檢查

```http
GET /api/health
```

Edge 傳送端不需傳經緯度；歷史通報與地圖座標一律取自該攝影機編號對應的
`cameras` 資料列。

## 2. 人員異常

```http
POST /api/edge/human
X-Camera-ID: CAM-TEST-001
X-Verification-Key: TESTKEY000000001
Content-Type: application/json
```

```json
{
  "details": "偵測到 SOS 手勢"
}
```

成功回應：HTTP 201。

## 3. 人員墜落

```http
POST /api/edge/fall
X-Camera-ID: CAM-TEST-001
X-Verification-Key: TESTKEY000000001
Content-Type: application/json
```

```json
{
  "latitude": 25.033,
  "longitude": 121.5654,
  "details": "偵測到人員墜落"
}
```

成功回應：HTTP 201。若同一攝影機／感測器在 5 秒內重複送出墜落事件，第一筆回 HTTP 201 並正常記錄及推送；後續重複請求回 HTTP 200（`duplicate: true`），不新增紀錄或推送。

## 4. 系統測試

Edge 的 USB 週期測試使用此 API，不會當成人員異常，也不會觸發 LINE 緊急通知。

```http
POST /api/edge/test
X-Camera-ID: CAM-TEST-001
X-Verification-Key: TESTKEY000000001
Content-Type: application/json
```

```json
{
  "details": "[2026-12-14 16:00:00] ESP32 USB 每分鐘連線測試訊息"
}
```

成功回應：HTTP 201，`event_type` 為 `系統測試`。既有資料庫需套用
`backend/database/data.sql` 中的 `ALTER TABLE event_records` 升級語句。

## 網頁資料 API

- `GET /api/events?limit=100&status=已通報`
- `GET /api/cameras`
- `PATCH /api/events/{event_id}`

`PATCH` 範例：

```json
{
  "status": "處理中",
  "details": "已派遣管理人員前往確認"
}
```

允許狀態：`已通報`、`處理中`、`處理完畢`。
