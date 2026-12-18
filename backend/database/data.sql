-- 工地 SOS 手勢辨識系統資料庫規格
CREATE DATABASE IF NOT
    EXISTS site_sos CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE site_sos;

CREATE TABLE IF NOT EXISTS cameras (
    camera_id VARCHAR(64) PRIMARY KEY COMMENT '攝影機編號',
    latitude DECIMAL(10, 7) NOT NULL COMMENT '緯度',
    longitude DECIMAL(10, 7) NOT NULL COMMENT '經度',
    joined_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入系統日期',
    verification_key CHAR(16) NOT NULL COMMENT '16 字元驗證金鑰',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_cameras_verification_key (verification_key)
) ENGINE=InnoDB COMMENT='攝影機基本資訊';

CREATE TABLE IF NOT EXISTS event_records (
    event_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    reported_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '通報時間',
    camera_id VARCHAR(64) NOT NULL COMMENT '感測器編號',
    latitude DECIMAL(10, 7) NOT NULL COMMENT '緯度',
    longitude DECIMAL(10, 7) NOT NULL COMMENT '經度',
    event_type ENUM('環境異常', '人員異常', '人員墜落', '系統測試') NOT NULL COMMENT '事件類型',
    event_status ENUM('已通報', '處理中', '處理完畢') NOT NULL DEFAULT '已通報',
    details TEXT NULL COMMENT '管理者事後資訊',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_event_camera FOREIGN KEY (camera_id)
        REFERENCES cameras(camera_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    INDEX idx_event_reported_at (reported_at),
    INDEX idx_event_status (event_status),
    INDEX idx_event_camera (camera_id)
) ENGINE=InnoDB COMMENT='歷史通報紀錄';

-- Also upgrades an existing installation without recreating the table.
ALTER TABLE event_records
    MODIFY COLUMN event_type
        ENUM('環境異常', '人員異常', '人員墜落', '系統測試')
        NOT NULL COMMENT '事件類型';

ALTER TABLE event_records
    MODIFY COLUMN reported_at DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6) COMMENT '通報時間';

INSERT INTO cameras
    (camera_id, latitude, longitude, joined_at, verification_key)
VALUES
    ('CAM-TEST-001', 24.1817778, 120.6465278, NOW(), 'TESTKEY000000001')
ON DUPLICATE KEY UPDATE camera_id = VALUES(camera_id);