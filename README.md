# InspectFlow · 智能视觉检测与自动化分拣系统

系统识别卡纸的缺口、污渍和折痕。USB 摄像头接在 Windows 电脑上，Python 负责定位卡纸、裁剪图像、识别颜色和检查托盘。ESP32-S3 接收图像，运行 C 语言视觉算法，综合多帧结果控制舵机。Spring Boot 提供检测记录、统计图表和设备心跳查询。

## 实机演示

[![蓝色卡纸进入检测区域，舵机带动托盘翻转并回位](docs/media/preview.gif)](docs/media/sorting.mp4)

**[查看双向分拣视频 · 16 秒](docs/media/sorting.mp4)**　·　[下载 MP4](https://raw.githubusercontent.com/ZZZAAA-J/InspectFlow-Demo/main/docs/media/sorting.mp4)

动图展示右向分流。视频从第 8 秒开始展示左向分流，右侧同步放大检测窗口。两段均为原速实拍，已静音。左右方向以设备指令为准。

| 实验台全景 | 控制板与执行机构 |
| :--- | :--- |
| ![摄像头位于托盘上方，电脑显示预览界面](docs/media/setup.jpg) | ![ESP32-S3、LCD 与舵机接线](docs/media/controller.jpg) |
| USB 摄像头俯拍托盘。拍照时处于 OFF 预览模式。 | LCD 显示 WAIT CARD，蓝色舵机连接分拣托盘。 |

## 数据流

```mermaid
flowchart LR
    Camera[USB 摄像头] --> PC[Python / OpenCV]
    PC -->|WiFi TCP · 256×256 JPEG| ESP[ESP32-S3]
    ESP -->|单帧结果和分拣状态| PC
    ESP --> LCD[LCD]
    ESP -->|LEDC PWM| Servo[舵机]
    PC -->|先保存检测事件| DB[(SQLite)]
    DB --> Worker[上传线程]
    Worker -->|HTTP| API[Spring Boot]
    PC -->|每 5 秒心跳| API
    API -->|MyBatis-Plus| SQL[(MySQL)]
    Web[管理页面] --> API
```

## 从哪里读代码

| 目录 | 入口 | 关注点 |
| --- | --- | --- |
| 设备固件 | [vision.c](firmware/main/vision.c) · [sorter.h](firmware/main/sorter.h) | 缺陷特征、多帧判定、回中与异常锁定 |
| 采集与通信 | [live_sort.py](gateway/live_sort.py) · [network.h](firmware/main/network.h) | TCP 通信、图像处理、断线后重新进入预览 |
| 离线记录 | [offline_store.py](gateway/offline_store.py) · [uploader.py](gateway/uploader.py) | 本地事务、指数退避、失败隔离 |
| 心跳 | [heartbeat.py](gateway/heartbeat.py) · [DeviceService.java](server/src/main/java/com/inspectflow/server/service/DeviceService.java) | 互斥锁、不可变快照、超时判定 |
| 后端与网页 | [Java 源码](server/src/main/java/com/inspectflow/server) · [静态页面](server/src/main/resources/static) | REST 接口、分页和统计查询 |
| 数据库 | [schema.sql](database/schema.sql) | MySQL 初始化、事件唯一索引 |

## 三个可以复现的故障场景

| 场景 | 预期行为 | 核对方法 |
| --- | --- | --- |
| 后端暂时不可用 | 待上传记录保存在 SQLite，重启后继续上传 | 比对补传前后的 eventId 和数据库行数 |
| 服务端保存成功但响应丢失 | 使用原 eventId 重试，内容一致时按重复成功处理 | MySQL 只有一条对应记录，SQLite 待上传项清除 |
| TCP 连接中断 | 尝试重新建立连接，恢复到分拣关闭状态 | 查看连接日志及 OFF 状态，确认没有重放分拣动作 |

原机测试中，断服期间保存的 3 条记录在 Python 重启后全部补传，MySQL 总数从 29 增至 32，三个原始事件编号各出现一次。一次预览模式下主动断开 TCP 后，首次重连约 203 ms 收到停止状态响应。两次测量均来自开发机，不能用来推断长期可靠性或识别准确率。

## 在 Windows 上运行

### 1. 先运行无需设备的测试

使用 Python 3.11，在仓库根目录打开 PowerShell。以下测试使用临时 SQLite 数据库和模拟 HTTP 响应。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r gateway\requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### 2. 启动管理平台

准备 JDK 25 和 MySQL。先创建空库 inspectflow，选中该库后执行 [database/schema.sql](database/schema.sql)。建表脚本不会迁移已有表。后端默认连接本机 3306 端口，可通过 SPRING_DATASOURCE_URL 覆盖。首次运行 Maven Wrapper 需要下载依赖。

```powershell
cd server
$cred = Get-Credential -Message "MySQL"
$env:SPRING_DATASOURCE_USERNAME = $cred.UserName
$env:SPRING_DATASOURCE_PASSWORD = $cred.GetNetworkCredential().Password
try { .\mvnw.cmd spring-boot:run }
finally { Remove-Item Env:SPRING_DATASOURCE_PASSWORD }
```

访问 [检测总览](http://127.0.0.1:50442/) 或 [设备信息](http://127.0.0.1:50442/#device)。原版服务已运行时请勿重复启动。默认只监听本机，网页由后端直接提供。

### 3. 连接设备并预览

使用运行匹配固件的 ESP32-S3、Windows 2.4 GHz 移动热点和 USB 摄像头。[wifi.py](gateway/wifi.py) 默认使用 COM8 进行串口配网，[live_sort.py](gateway/live_sort.py) 按名称 USB 2.0 Camera 选择摄像头。更换硬件时核对这两处以及 [色彩标定](gateway/color_config.json)。固件使用 ESP-IDF，目标 esp32s3，构建前核对 [存储配置](firmware/sdkconfig.defaults) 和板卡引脚。

在第二个 PowerShell 窗口从根目录启动预览。先退出原版检测程序，避免摄像头和串口冲突。

```powershell
.\.venv\Scripts\python.exe gateway\live_sort.py
```

默认锁定真实分拣。按 S 进入模拟，按 X 停止，Esc 退出。真实分拣需额外传入 --motor，确认托盘清空、人员远离运动机构后按 A，再于 5 秒内按 Y。SIM 用于演示分流，正式检测事件由 AUTO 模式产生。

## 数据与限制

- 心跳上报最新状态，后端收到心跳不超过 15 秒且 espConnected 为真时显示在线。网页设备页每 5 秒刷新。离线后显示的队列数量来自上一次心跳。
- 网关将待上传记录保存在 gateway/offline.db。切换目录前检查旧版本的待上传记录，避免遗漏。仓库不含实验数据、运行数据库、热点密码和烧录镜像。
- 检测合格率表示 OK 记录占比。评估识别准确率需要逐条对照人工标签。分流指令无法证明卡纸已实际落下。
- 当前依赖电脑采集图像、串口配网和网关转发。开发板重启或地址变化后可能需要重新配网。默认设备编号为 ESP32-S3-001。

## 项目状态

- [x] ESP32-S3 板端缺陷检测
- [x] 自动分拣与异常保护
- [x] WiFi 通信与断线重连
- [x] SQLite 离线持久化
- [x] Spring Boot 后端
- [x] MySQL 数据存储
- [x] 设备心跳监控
- [x] Web 数据可视化