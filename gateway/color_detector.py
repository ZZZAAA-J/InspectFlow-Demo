import cv2 as cv
import numpy as np
import json
from pathlib import Path

# 从训练集计算得到的颜色参考值
COLOR_REFERENCES = {
    "blue":    [105, 155, 60],
    "cream":   [159, 130, 194],
    "green":   [116, 78, 169],
    "mint":    [162, 99, 150],
    "orange":  [134, 182, 191],
    "pink":    [139, 173, 148],
    "purple":  [111, 149, 96],
    "red":     [123, 202, 190],
    "skyblue": [146, 119, 104],
    "yellow":  [152, 110, 172]
}

config_path = Path(__file__).with_name("color_config.json")

if config_path.exists():
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        if isinstance(config, dict) and config.keys() == COLOR_REFERENCES.keys():
            COLOR_REFERENCES = config
            print("已加载现场标定参数")
        else:
            print("配置字段异常，使用默认参数")

    except (OSError, ValueError):
        print("配置读取失败，使用默认参数")

else:
    print("未找到标定文件，使用默认参数")

def detect_color(roi):

    # 获取图片尺寸
    h, w = roi.shape[:2]

    # 截取中心区域
    patch = roi[h//3:2*h//3, w//3:2*w//3]

    # 计算平均颜色
    mean_color = cv.resize(
        patch, (1, 1),
        interpolation=cv.INTER_AREA
    )

    # 转换为Lab颜色空间
    lab = cv.cvtColor(
        mean_color, cv.COLOR_BGR2LAB
    )[0, 0].astype(float)

    # 寻找距离最近的颜色
    best_color = None
    min_distance = float("inf")

    for color, reference in COLOR_REFERENCES.items():

        distance = np.linalg.norm(lab - reference)

        if distance < min_distance:
            min_distance = distance
            best_color = color

        print(
        f"Lab: {lab} | "
        f"Color: {best_color} | "
        f"Distance: {min_distance:.2f}"
        )

    return best_color
