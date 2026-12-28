package com.inspectflow.server.mapper;

import com.inspectflow.server.dto.DefectStatistics;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.inspectflow.server.entity.InspectionRecordEntity;
import com.inspectflow.server.dto.StatisticsOverview;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import com.inspectflow.server.dto.ColorStatistics;
import java.util.List;

import com.inspectflow.server.dto.TrendStatistics;
import java.time.LocalDate;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface InspectionRecordMapper
        extends BaseMapper<InspectionRecordEntity> {

        @Select("""
        SELECT
                color,

                COUNT(*) AS totalCount,

                COUNT(CASE WHEN result = 'OK'
                THEN 1 END) AS okCount,

                COUNT(CASE WHEN result = 'NG'
                THEN 1 END) AS ngCount,

                ROUND(
                COUNT(CASE WHEN result = 'OK'
                        THEN 1 END) * 100.0
                / NULLIF(COUNT(*), 0),
                2
                ) AS passRate

        FROM inspection_record
        GROUP BY color
        ORDER BY totalCount DESC, color ASC
        """)
        List<ColorStatistics> selectColorStatistics();

    @Select("""
        SELECT
            COUNT(*) AS totalCount,

            COUNT(CASE WHEN result = 'OK'
                THEN 1 END) AS okCount,

            COUNT(CASE WHEN result = 'NG'
                THEN 1 END) AS ngCount,

            ROUND(
                COUNT(CASE WHEN result = 'OK'
                    THEN 1 END) * 100.0
                / NULLIF(COUNT(*), 0),
                2
            ) AS passRate,

            ROUND(AVG(process_time), 2) AS avgProcessTime

        FROM inspection_record
        """)
    StatisticsOverview selectOverview();
        @Select("""
        SELECT
                COUNT(*) AS totalNgCount,

                COUNT(CASE
                WHEN FIND_IN_SET('notch', defect) > 0
                THEN 1 END) AS notchCount,

                COUNT(CASE
                WHEN FIND_IN_SET('spot', defect) > 0
                THEN 1 END) AS spotCount,

                COUNT(CASE
                WHEN FIND_IN_SET('crease', defect) > 0
                THEN 1 END) AS creaseCount,

                COUNT(CASE
                WHEN defect = 'unknown' OR defect IS NULL
                THEN 1 END) AS unknownCount

        FROM inspection_record
        WHERE result = 'NG'
        """)
        DefectStatistics selectDefectStatistics();

        @Select("""
        SELECT
                DATE(created_at) AS date,
                COUNT(*) AS totalCount,

                COUNT(CASE WHEN result = 'OK'
                THEN 1 END) AS okCount,

                COUNT(CASE WHEN result = 'NG'
                THEN 1 END) AS ngCount

        FROM inspection_record

        WHERE created_at >= #{startDate}
        AND created_at < #{endDate}

        GROUP BY DATE(created_at)

        ORDER BY date ASC
        """)
        List<TrendStatistics> selectTrend(
        @Param("startDate") LocalDate startDate,
        @Param("endDate") LocalDate endDate
        );

    @Select("""
        SELECT
            COUNT(*) AS totalCount,

            COUNT(CASE WHEN result = 'OK'
                THEN 1 END) AS okCount,

            COUNT(CASE WHEN result = 'NG'
                THEN 1 END) AS ngCount

        FROM inspection_record
        WHERE device_id = #{deviceId}
        """)
    StatisticsOverview selectDeviceOverview(
        @Param("deviceId") String deviceId
    );
}
