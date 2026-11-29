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

## Edge 端測試

在 edge 電腦建立 `edge/.env`：

```text
SOS_HOST=主機區網IP
SOS_PORT=5000
SOS_USE_HTTPS=true
SOS_VERIFY_TLS=false
DEVICE_ID=CAM-TEST-001
VERIFICATION_KEY=TESTKEY000000001
```

執行：

```powershell
cd edge
python -m pip install -r requirements.txt
python main.py health
python main.py human --details "偵測到SOS手勢"
python main.py environment --details "偵測到環境異常"
python main.py fall --details "偵測到人員墜落"
```

跨電腦傳送時，主機需監聽 `0.0.0.0:5000`，edge 電腦連線的 IP 必須是主機的區網 IP。
Windows 防火牆需允許對應 TCP Port；使用自簽憑證時可先將 `SOS_VERIFY_TLS=false`。