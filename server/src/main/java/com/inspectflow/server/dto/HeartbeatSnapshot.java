package com.inspectflow.server.dto;

import java.time.LocalDateTime;

public record HeartbeatSnapshot(
    String deviceId,
    Boolean espConnected,
    String mode,
    Integer pendingCount,
    Integer failedCount,
    LocalDateTime lastHeartbeat
) {}
