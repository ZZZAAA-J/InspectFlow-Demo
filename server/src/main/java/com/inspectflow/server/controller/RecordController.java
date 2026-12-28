package com.inspectflow.server.controller;

import com.inspectflow.server.dto.InspectionRecord;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.http.ResponseEntity;
import com.inspectflow.server.service.InspectionRecordService;

import jakarta.servlet.http.HttpServletResponse;

import com.inspectflow.server.entity.InspectionRecordEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import lombok.RequiredArgsConstructor;

import java.io.IOException;
import java.util.List;
import com.inspectflow.server.enums.SaveResult;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import org.springframework.web.bind.annotation.RequestParam;

@RestController
@RequiredArgsConstructor
public class RecordController {

    private final InspectionRecordService recordService;

    @GetMapping("/api/records/{id}")
    public ResponseEntity<InspectionRecordEntity> getRecord(
        @PathVariable("id") Long id) {

    InspectionRecordEntity record = recordService.getById(id);

    if (record == null) {
        return ResponseEntity.notFound().build();
    }

    return ResponseEntity.ok(record);
    }

    @GetMapping("/api/records")
    public ResponseEntity<List<InspectionRecordEntity>> getAllRecords() {

        List<InspectionRecordEntity> records = recordService.getAllRecords();

        return ResponseEntity.ok(records);
    }

    @PostMapping("/api/records")
    public ResponseEntity<String> receiveRecord(@RequestBody InspectionRecord record) {

        System.out.println("收到检测记录");

        if (record.getEventId() == null || record.getEventId().isEmpty()){
            return ResponseEntity.badRequest().body("事件编号不能为空");
        }else{
            System.out.println("设备编号：" + record.getDeviceId());
        }

        if (!"NG".equals(record.getResult()) && !"OK".equals(record.getResult())){
            return ResponseEntity.badRequest().body("检测结果不合法");
        }else{
            System.out.println("检测结果：" + record.getResult());
        }

        if (record.getProcessTime() <= 0){
            return ResponseEntity.badRequest().body("检测耗时不合法");
        }else{
            System.out.println("检测耗时：" + record.getProcessTime());
        }

        System.out.println("卡纸颜色：" + record.getColor());
        System.out.println("缺陷类型：" + record.getDefect());


        SaveResult result = recordService.saveRecord(record);

        return switch (result) {

            case CREATED ->
                ResponseEntity.ok("保存成功");

            case DUPLICATE ->
                ResponseEntity.ok("重复上传，记录已存在");

            case CONFLICT ->
                ResponseEntity.status(409).body("事件编号冲突");
        };
    }

    @GetMapping("/api/records/page")
    public ResponseEntity<Page<InspectionRecordEntity>> getRecordPage(
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(defaultValue = "10") int size,
            @RequestParam(required = false) String color,
            @RequestParam(required = false) String result) {

        if (page < 1 || size < 1 || size > 100) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.ok(
            recordService.getRecordPage(page, size, color, result)
        );
    }

    @GetMapping("/api/records/export")
    public void exportExcel(HttpServletResponse response)
            throws IOException {

        response.setContentType(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        );

        response.setHeader(
            "Content-Disposition",
            "attachment; filename=\"inspection.xlsx\""
        );

        recordService.exportExcel(response.getOutputStream());
    }
}
