package com.inspectflow.server.dto;

import lombok.Data;

@Data
public class DeviceHeartbeat {

    private String deviceId;

    private Boolean espConnected;

    private String mode;

    private Integer pendingCount;

    private Integer failedCount;
}
