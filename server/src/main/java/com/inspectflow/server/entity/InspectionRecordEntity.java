package com.inspectflow.server.entity;

import lombok.Data;
import com.baomidou.mybatisplus.annotation.TableName;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.IdType;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("inspection_record")
public class InspectionRecordEntity {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String eventId;

    private String deviceId;

    private String color;

    private String result;

    private String defect;

    private BigDecimal processTime;

    private LocalDateTime createdAt;
}
