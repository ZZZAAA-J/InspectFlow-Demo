package com.inspectflow.server.dto;

import lombok.Data;
import java.math.BigDecimal;

@Data
public class StatisticsOverview {

    private Long totalCount;

    private Long okCount;

    private Long ngCount;

    private BigDecimal passRate;

    private BigDecimal avgProcessTime;
}
