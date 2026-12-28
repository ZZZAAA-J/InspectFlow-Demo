CREATE TABLE IF NOT EXISTS inspection_record (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    event_id VARCHAR(36) NOT NULL UNIQUE,
    device_id VARCHAR(32) NOT NULL,
    color VARCHAR(20) NOT NULL,
    result VARCHAR(2) NOT NULL,
    defect VARCHAR(32),
    process_time DECIMAL(10,2) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_created_at (created_at)
) DEFAULT CHARSET=utf8mb4;
