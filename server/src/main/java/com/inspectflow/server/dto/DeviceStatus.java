package com.inspectflow.server.dto;

import lombok.Data;

import java.time.LocalDateTime;

import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;

@Data
@AllArgsConstructor
@NoArgsConstructor
public class DeviceStatus {

    private String deviceId;
    private boolean online;

    private Long totalCount;
    private Long okCount;
    private Long ngCount;

    private String mode;
    private Integer pendingCount;
    private Integer failedCount;

    private LocalDateTime lastHeartbeat;
}
