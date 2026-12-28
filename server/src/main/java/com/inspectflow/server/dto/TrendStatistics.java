package com.inspectflow.server.dto;

import lombok.Data;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import java.time.LocalDate;

@Data
@AllArgsConstructor
@NoArgsConstructor
public class TrendStatistics {

    private LocalDate date;

    private Long totalCount;

    private Long okCount;

    private Long ngCount;
}
