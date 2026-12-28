package com.inspectflow.server.dto;

import lombok.Data;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;

@Data
//生成 getter、setter、toString、equals、hashCode 等方法
@AllArgsConstructor
//生成全参构造方法
@NoArgsConstructor
//生成无参构造方法
public class InspectionRecord {

    private String eventId;
    private String deviceId;
    private String color;
    private String result;
    private String defect;
    private float processTime;
}
