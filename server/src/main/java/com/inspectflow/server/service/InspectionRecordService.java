package com.inspectflow.server.service;

import com.inspectflow.server.entity.InspectionRecordEntity;
import com.inspectflow.server.mapper.InspectionRecordMapper;
import org.springframework.stereotype.Service;
import java.util.List;
import com.inspectflow.server.dto.InspectionRecord;
import java.math.BigDecimal;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import java.util.Objects;
import java.math.RoundingMode;
import com.inspectflow.server.enums.SaveResult;
import org.springframework.dao.DuplicateKeyException;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;

import org.springframework.util.StringUtils;

import java.io.OutputStream;
import java.io.IOException;
import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

@Service
public class InspectionRecordService {

    private final InspectionRecordMapper recordMapper;

    public InspectionRecordService(
            InspectionRecordMapper recordMapper) {
        this.recordMapper = recordMapper;
    }

    public InspectionRecordEntity getById(Long id) {
        return recordMapper.selectById(id);
    }

    public List<InspectionRecordEntity> getAllRecords() {
        return recordMapper.selectList(null);
    }

    public InspectionRecordEntity getByEventId(String eventId) {

        LambdaQueryWrapper<InspectionRecordEntity> wrapper =
            new LambdaQueryWrapper<>();

        wrapper.eq(InspectionRecordEntity::getEventId, eventId);

        return recordMapper.selectOne(wrapper);
    }

    public SaveResult saveRecord(InspectionRecord record) {

        InspectionRecordEntity entity = new InspectionRecordEntity();

        entity.setEventId(record.getEventId());
        entity.setDeviceId(record.getDeviceId());
        entity.setColor(record.getColor());
        entity.setResult(record.getResult());
        entity.setDefect(record.getDefect());

        entity.setProcessTime(
            new BigDecimal(Float.toString(record.getProcessTime()))
                .setScale(2, RoundingMode.HALF_UP)
        );

        try {

            int rows = recordMapper.insert(entity);

            if (rows != 1) {
                throw new IllegalStateException("写入记录失败");
            }

            return SaveResult.CREATED;

        } catch (DuplicateKeyException e) {

            InspectionRecordEntity existing =
                    getByEventId(record.getEventId());

            if (existing == null) {
                throw e;
            }

            if (isSameRecord(existing, entity)) {
                return SaveResult.DUPLICATE;
            }

            return SaveResult.CONFLICT;
        }
    }

    private boolean isSameRecord(
        InspectionRecordEntity existing,
        InspectionRecordEntity incoming) {

        return Objects.equals(existing.getDeviceId(), incoming.getDeviceId())
            && Objects.equals(existing.getColor(), incoming.getColor())
            && Objects.equals(existing.getResult(), incoming.getResult())
            && Objects.equals(existing.getDefect(), incoming.getDefect())
            && existing.getProcessTime().compareTo(incoming.getProcessTime()) == 0;
    }

    public Page<InspectionRecordEntity> getRecordPage(
            int page, int size, String color, String result) {

        Page<InspectionRecordEntity> pageInfo =
                new Page<>(page, size);

        LambdaQueryWrapper<InspectionRecordEntity> wrapper =
                new LambdaQueryWrapper<>();

        // 按颜色筛选
        wrapper.eq(
            StringUtils.hasText(color),
            InspectionRecordEntity::getColor,
            color
        );

        // 按检测结果筛选
        wrapper.eq(
            StringUtils.hasText(result),
            InspectionRecordEntity::getResult,
            result
        );

        // 按ID降序排列
        wrapper.orderByDesc(InspectionRecordEntity::getId);

        return recordMapper.selectPage(pageInfo, wrapper);
    }

    public void exportExcel(OutputStream out) throws IOException {

        List<InspectionRecordEntity> records = getAllRecords();

        try (Workbook workbook = new XSSFWorkbook()) {

            Sheet sheet = workbook.createSheet("检测记录");

            Row header = sheet.createRow(0);

            header.createCell(0).setCellValue("设备编号");
            header.createCell(1).setCellValue("颜色");
            header.createCell(2).setCellValue("检测结果");
            header.createCell(3).setCellValue("缺陷类型");
            header.createCell(4).setCellValue("检测耗时(ms)");

            for (int i = 0; i < records.size(); i++) {

                InspectionRecordEntity record = records.get(i);

                Row row = sheet.createRow(i + 1);

                row.createCell(0).setCellValue(record.getDeviceId());
                row.createCell(1).setCellValue(record.getColor());
                row.createCell(2).setCellValue(record.getResult());
                row.createCell(3).setCellValue(
                    record.getDefect() == null ? "无" : record.getDefect()
                );
                row.createCell(4).setCellValue(record.getProcessTime().doubleValue());
            }

            workbook.write(out);
        }
    }
}
