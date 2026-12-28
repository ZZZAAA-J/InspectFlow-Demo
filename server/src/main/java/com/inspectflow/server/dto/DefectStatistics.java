package com.inspectflow.server.dto;

import lombok.Data;

@Data
public class DefectStatistics {

    private Long totalNgCount;

    private Long notchCount;

    private Long spotCount;

    private Long creaseCount;

    private Long unknownCount;
}
