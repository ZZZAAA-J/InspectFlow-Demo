package com.inspectflow.server.controller;

import com.inspectflow.server.dto.StatisticsOverview;
import com.inspectflow.server.service.StatisticsService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import lombok.RequiredArgsConstructor;

import com.inspectflow.server.dto.DefectStatistics;

import com.inspectflow.server.dto.ColorStatistics;
import java.util.List;

import com.inspectflow.server.dto.TrendStatistics;

@RestController
@RequestMapping("/api/statistics")
@RequiredArgsConstructor
public class StatisticsController {

    private final StatisticsService statisticsService;

    @GetMapping("/overview")
    public StatisticsOverview getOverview() {
        return statisticsService.getOverview();
    }

    @GetMapping("/defects")
    public DefectStatistics getDefectStatistics() {
        return statisticsService.getDefectStatistics();
    }

    @GetMapping("/colors")
    public List<ColorStatistics> getColorStatistics() {
        return statisticsService.getColorStatistics();
    }

    @GetMapping("/trend")
    public List<TrendStatistics> getTrend() {
        return statisticsService.getTrend();
    }
}
