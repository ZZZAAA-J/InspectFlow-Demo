package com.inspectflow.server;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.inspectflow.server.entity.InspectionRecordEntity;
import com.inspectflow.server.mapper.InspectionRecordMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@Transactional(readOnly = true)
class InspectionPaginationTests {
    @Autowired
    private InspectionRecordMapper mapper;

    @Test
    void pageSizeAndActualRecordCount() {
        long total = mapper.selectCount(null);
        long pages = (total + 9) / 10;
        for (long number : new long[]{1, 3, pages + 1}) {
            var page = mapper.selectPage(new Page<InspectionRecordEntity>(number, 10),
                    Wrappers.<InspectionRecordEntity>lambdaQuery().orderByDesc(InspectionRecordEntity::getId));
            System.out.printf("page=%d total=%d pages=%d size=%d rows=%d%n",
                    page.getCurrent(), page.getTotal(), page.getPages(), page.getSize(), page.getRecords().size());
            assertEquals(total, page.getTotal());
            assertEquals(pages, page.getPages());
            assertEquals(number, page.getCurrent());
            assertEquals(10, page.getSize());
            assertEquals(Math.clamp(total - (number - 1) * 10, 0, 10), page.getRecords().size());
        }
    }
}
