package com.inspectflow.server.service;

import com.inspectflow.server.dto.StatisticsOverview;
import com.inspectflow.server.mapper.InspectionRecordMapper;
import org.springframework.stereotype.Service;
import lombok.RequiredArgsConstructor;

import com.inspectflow.server.dto.DefectStatistics;

import com.inspectflow.server.dto.ColorStatistics;
import java.util.List;

import com.inspectflow.server.dto.TrendStatistics;
import java.time.LocalDate;
import java.util.Map;
import java.util.HashMap;
import java.util.ArrayList;

@Service
@RequiredArgsConstructor
public class StatisticsService {

    private final InspectionRecordMapper recordMapper;

    public StatisticsOverview getOverview() {
        return recordMapper.selectOverview();
    }

    public DefectStatistics getDefectStatistics() {
        return recordMapper.selectDefectStatistics();
    }

    public List<ColorStatistics> getColorStatistics() {
        return recordMapper.selectColorStatistics();
    }

    public List<TrendStatistics> getTrend() {

        // 1. 确定查询时间范围
        LocalDate today = LocalDate.now();
        LocalDate startDate = today.minusDays(6);
        LocalDate endDate = today.plusDays(1);

        // 2. 从数据库查询统计结果
        List<TrendStatistics> records =
                recordMapper.selectTrend(startDate, endDate);

        // 3. 将查询结果存入Map
        Map<LocalDate, TrendStatistics> map = new HashMap<>();

        for (TrendStatistics record : records) {
            map.put(record.getDate(), record);
        }

        // 4. 创建最终返回的集合
        List<TrendStatistics> result = new ArrayList<>();

        // 5. 补齐缺失的日期
        for (int i = 0; i < 7; i++) {

            LocalDate date = startDate.plusDays(i);

            TrendStatistics data = map.getOrDefault(
                    date,
                    new TrendStatistics(date, 0L, 0L, 0L)
            );

            result.add(data);
        }

        return result;
    }
}
