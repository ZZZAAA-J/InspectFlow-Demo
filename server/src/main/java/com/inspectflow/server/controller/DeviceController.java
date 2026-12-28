package com.inspectflow.server.controller;

import com.inspectflow.server.dto.DeviceStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import com.inspectflow.server.service.DeviceService;
import com.inspectflow.server.dto.DeviceHeartbeat;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.http.ResponseEntity;

@RestController
public class DeviceController {

    @GetMapping("/api/device/status")
    public DeviceStatus getDeviceStatus() {

        return deviceService.getDeviceStatus("ESP32-S3-001");
    }

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @PostMapping("/api/device/heartbeat")
    public ResponseEntity<String> receiveHeartbeat(
            @RequestBody DeviceHeartbeat heartbeat) {

        if (heartbeat.getDeviceId() == null
                || heartbeat.getDeviceId().isBlank()) {
            return ResponseEntity.badRequest().body("设备编号不能为空");
        }

        if (heartbeat.getEspConnected() == null) {
            return ResponseEntity.badRequest().body("连接状态不能为空");
        }

        deviceService.updateHeartbeat(heartbeat);

        return ResponseEntity.ok("心跳接收成功");
    }
}
