package com.inspectflow.server.service;

import java.time.LocalDateTime;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Service;

import com.inspectflow.server.dto.DeviceHeartbeat;
import com.inspectflow.server.dto.DeviceStatus;

import java.time.Duration;

import com.inspectflow.server.dto.HeartbeatSnapshot;

import com.inspectflow.server.mapper.InspectionRecordMapper;
import com.inspectflow.server.dto.StatisticsOverview;

@Service
    public class DeviceService {

    private final Map<String, HeartbeatSnapshot> heartbeatMap
            = new ConcurrentHashMap<>();

    public void updateHeartbeat(DeviceHeartbeat heartbeat) {

        HeartbeatSnapshot snapshot = new HeartbeatSnapshot(
            heartbeat.getDeviceId(),
            heartbeat.getEspConnected(),
            heartbeat.getMode(),
            heartbeat.getPendingCount(),
            heartbeat.getFailedCount(),
            LocalDateTime.now()
        );

        heartbeatMap.put(snapshot.deviceId(), snapshot);
    }

    public boolean isOnline(String deviceId) {

        HeartbeatSnapshot snapshot = heartbeatMap.get(deviceId);

        if (snapshot == null) {
            return false;
        }

        Duration duration = Duration.between(
            snapshot.lastHeartbeat(),
            LocalDateTime.now()
        );

        return duration.compareTo(Duration.ofSeconds(15)) <= 0
            && Boolean.TRUE.equals(snapshot.espConnected());
    }

    private final InspectionRecordMapper recordMapper;

    public DeviceService(InspectionRecordMapper recordMapper) {
        this.recordMapper = recordMapper;
    }

    public DeviceStatus getDeviceStatus(String deviceId) {

        DeviceStatus status = new DeviceStatus();

        HeartbeatSnapshot snapshot = heartbeatMap.get(deviceId);

        StatisticsOverview overview =
            recordMapper.selectDeviceOverview(deviceId);

        status.setDeviceId(deviceId);

        status.setTotalCount(overview.getTotalCount());
        status.setOkCount(overview.getOkCount());
        status.setNgCount(overview.getNgCount());

        if (snapshot != null) {

            status.setMode(snapshot.mode());
            status.setPendingCount(snapshot.pendingCount());
            status.setFailedCount(snapshot.failedCount());
            status.setLastHeartbeat(snapshot.lastHeartbeat());

            Duration duration = Duration.between(
                snapshot.lastHeartbeat(),
                LocalDateTime.now()
            );

            status.setOnline(
                duration.compareTo(Duration.ofSeconds(15)) <= 0
                && Boolean.TRUE.equals(snapshot.espConnected())
            );

        } else {
            status.setOnline(false);
        }

        return status;
    }
}
