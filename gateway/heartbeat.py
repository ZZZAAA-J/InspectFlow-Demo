import threading

import requests
import time
import offline_store

from uploader import DEVICE_ID

import sqlite3

HEARTBEAT_URL = "http://127.0.0.1:50442/api/device/heartbeat"

state_lock = threading.Lock()

esp_connected = False
mode = "OFF"


def update_state(connected, current_mode):

    global esp_connected, mode

    with state_lock:
        esp_connected = connected
        mode = current_mode


def get_state():

    with state_lock:
        return esp_connected, mode

def send_heartbeat():

    connected, current_mode = get_state()

    pending, failed = offline_store.get_record_counts()

    data = {
        "deviceId": DEVICE_ID,
        "espConnected": connected,
        "mode": current_mode,
        "pendingCount": pending,
        "failedCount": failed
    }

    try:
        response = requests.post(
            HEARTBEAT_URL,
            json=data,
            timeout=3
        )

        if response.status_code == 200:
            print("心跳发送成功")
        else:
            print("心跳发送失败：", response.status_code)

    except requests.exceptions.RequestException as e:
        print("心跳通信异常：", e)

HEARTBEAT_INTERVAL = 5


def heartbeat_worker():

    while True:

        start = time.monotonic()

        try:
            send_heartbeat()

        except sqlite3.Error as e:
            print("心跳数据库异常：", e)

        elapsed = time.monotonic() - start

        delay = max(0, HEARTBEAT_INTERVAL - elapsed)

        time.sleep(delay)

def start_heartbeat():

    offline_store.init_db()

    thread = threading.Thread(
        target=heartbeat_worker,
        daemon=True
    )

    thread.start()

    print("心跳线程已启动")
