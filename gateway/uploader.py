import requests
import threading
import queue
import time
import uuid

import offline_store

from enum import Enum

# 服务器配置
SERVER_URL = "http://127.0.0.1:50442/api/records"
DEVICE_ID = "ESP32-S3-001"

class UploadResult(Enum):
    SUCCESS = 1
    RETRY = 2
    FAILED = 3

# 上传配置
MAX_RETRIES = 3
TIMEOUT = 5

# 创建上传队列
upload_queue = queue.Queue(maxsize=1)

def upload_record(data):

    for attempt in range(MAX_RETRIES + 1):

        try:
            response = requests.post(
                SERVER_URL,
                json=data,
                timeout=TIMEOUT
            )

            if response.status_code == 200:
                print("上传成功：", response.text)
                return UploadResult.SUCCESS

            elif response.status_code == 400:
                print("数据不合法：", response.text)
                return UploadResult.FAILED

            elif response.status_code == 409:
                print("事件编号冲突：", response.text)
                return UploadResult.FAILED

            elif response.status_code in (500, 502, 503, 504):
                print("服务器异常：", response.status_code)

            else:
                print("其他响应：", response.status_code)
                return UploadResult.FAILED

        except requests.exceptions.Timeout:
            print("请求超时")

        except requests.exceptions.ConnectionError:
            print("服务器连接失败")

        except requests.exceptions.RequestException as e:
            print("请求异常：", e)
            return UploadResult.FAILED

        if attempt < MAX_RETRIES:
            delay = 2 ** attempt
            print(f"{delay}秒后重试")
            time.sleep(delay)

    print("已达到最大重试次数")
    return UploadResult.RETRY

#创建消费者线程
def upload_worker():

    while True:

        try:
            upload_queue.get(timeout=5)
            upload_queue.task_done()

        except queue.Empty:
            pass

        try:
            records = offline_store.get_records(10)

            for data in records:

                result = upload_record(data)

                if result == UploadResult.SUCCESS:
                    offline_store.delete_record(data["eventId"])
                    print("上传成功，本地记录已删除")

                elif result == UploadResult.RETRY:
                    print("暂时无法上传，保留本地记录")
                    time.sleep(5)
                    break

                elif result == UploadResult.FAILED:
                    offline_store.move_to_failed(
                        data, "服务器拒绝或请求异常"
                    )
                    print("异常记录已隔离")
                    continue

        except Exception as e:
            print("上传线程异常：", e)
            time.sleep(5)

#提供外部调用接口
def start_uploader():

    offline_store.init_db()

    thread = threading.Thread(
        target=upload_worker,
        daemon=True
    )

    thread.start()

    print("上传线程已启动")

def submit_record(color, result, defect, process_time):

    data = {
        "eventId": str(uuid.uuid4()),
        "deviceId": DEVICE_ID,
        "color": color,
        "result": result,
        "defect": defect,
        "processTime": process_time
    }

        # 先持久化保存
    try:
        offline_store.save_record(data)
        print("检测记录已保存到本地")

    except Exception as e:
        print("本地保存失败：", e)
        return False

    # 通知上传线程
    try:
        upload_queue.put_nowait(True)

    except queue.Full:
        pass

    return True
