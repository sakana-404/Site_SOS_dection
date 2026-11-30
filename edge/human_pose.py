# 人員異常手勢偵測與主機通報。

"""使用 YOLOv8n-pose 分析攝影機、影片或圖片中的人體姿勢。"""

from __future__ import annotations

# 標準函式庫：解析命令列參數與產生告警時間。
import argparse
import json
import time

# 第三方套件：OpenCV 負責畫面顯示，NumPy 負責座標運算，YOLO 負責姿勢偵測。
import cv2
import numpy as np
from ultralytics import YOLO

from sender import EdgeSender


# YOLOv8-pose 採用的 COCO 人體關鍵點索引；此程式只需要肩、肘、腕與髖部。
LEFT_SHOULDER, RIGHT_SHOULDER = 5, 6
LEFT_ELBOW, RIGHT_ELBOW = 7, 8
LEFT_WRIST, RIGHT_WRIST = 9, 10
LEFT_HIP, RIGHT_HIP = 11, 12


def parse_source(value: str) -> int | str:
    """整數字串視為攝影機編號，其餘內容保留為檔案路徑或串流網址。"""
    try:
        return int(value)
    except ValueError:
        return value


def build_parser() -> argparse.ArgumentParser:
    """建立並回傳程式所需的命令列參數解析器。"""

    parser = argparse.ArgumentParser(description=__doc__)
    # 輸入來源與模型設定。
    parser.add_argument(
        "--source",
        default="0",
        help="Camera index, video/image path, or stream URL (default: 0)",
    )
    parser.add_argument(
        "--model",
        default="yolov8n-pose.pt",
        help="YOLO pose weights (default: yolov8n-pose.pt)",
    )
    # 偵測信心門檻與求助姿勢需持續的影格數。
    parser.add_argument("--confidence", type=float, default=0.5)
    parser.add_argument(
        "--keypoint-confidence",
        type=float,
        default=0.45,
        help="Minimum confidence for keypoints used by the gesture rule",
    )
    parser.add_argument(
        "--hold-frames",
        type=int,
        default=5,
        help="Consecutive matching frames required before reporting an alert",
    )
    # 執行裝置與輸出檔案選項。
    parser.add_argument("--device", default=None, help="For example: cpu, 0, or 0,1")
    parser.add_argument("--save", action="store_true", help="Save annotated output to runs/")
    return parser


def is_distress_gesture(
    points: np.ndarray, confidences: np.ndarray, min_confidence: float
) -> bool:
    """判斷是否為「一手放胸前、另一手舉高」的求助姿勢，不限制左右手。

    所有距離都依被偵測者的肩寬與軀幹高度正規化，讓規則在不同拍攝距離下
    仍能維持一致效果。
    """
    # 基本檢查只強制要求雙肩與雙手腕；近距離半身畫面常看不到髖部，
    # 但仍可能完整呈現求助手勢。
    base_required = np.array(
        [LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_WRIST, RIGHT_WRIST]
    )
    if confidences is None or np.any(confidences[base_required] < min_confidence):
        return False

    # 計算肩膀中心與肩寬。肩寬太小通常代表偵測不可靠，直接略過。
    left_shoulder = points[LEFT_SHOULDER]
    right_shoulder = points[RIGHT_SHOULDER]
    shoulder_center = (left_shoulder + right_shoulder) / 2
    shoulder_width = float(np.linalg.norm(left_shoulder - right_shoulder))
    if shoulder_width < 10:
        return False

    hips_visible = (
        confidences[LEFT_HIP] >= min_confidence
        and confidences[RIGHT_HIP] >= min_confidence
    )
    if hips_visible:
        # 髖部可見時，依真實軀幹方向推算胸口中心與軀幹高度。
        hip_center = (points[LEFT_HIP] + points[RIGHT_HIP]) / 2
        torso_vector = hip_center - shoulder_center
        torso_height = float(np.linalg.norm(torso_vector))
        chest_center = shoulder_center + 0.30 * torso_vector
    else:
        # 半身畫面的備援估算；影像座標的 y 正方向為向下。
        torso_height = 1.6 * shoulder_width
        chest_center = shoulder_center + np.array([0.0, 0.48 * shoulder_width])

    # 以橢圓區域代表胸口，範圍隨人物尺寸縮放。
    chest_radius_x = 0.78 * shoulder_width
    chest_radius_y = max(0.52 * shoulder_width, 0.30 * torso_height)

    def at_chest(wrist_index: int) -> bool:
        """檢查指定手腕是否落在估算出的胸口橢圓範圍內。"""

        offset = points[wrist_index] - chest_center
        # 橢圓範圍可容許透視與交叉手臂造成的偏移，同時避免把自然下垂的手誤判為胸前。
        return (
            (offset[0] / chest_radius_x) ** 2
            + (offset[1] / chest_radius_y) ** 2
            <= 1.0
        )

    def raised(wrist_index: int, elbow_index: int, shoulder_index: int) -> bool:
        """檢查手臂是否主要朝上，並在手肘可見時進一步排除平舉。"""

        wrist = points[wrist_index]
        shoulder = points[shoulder_index]
        wrist_y = wrist[1]
        shoulder_line_y = min(left_shoulder[1], right_shoulder[1])
        vertical_rise = shoulder_line_y - wrist_y
        horizontal_reach = abs(wrist[0] - shoulder[0])

        # 手腕除了要明顯高於肩膀，垂直上升量也必須大於水平伸展量。
        # 這可排除向斜上方伸直、但實際上接近平舉的手臂。
        high_enough = vertical_rise >= 0.30 * shoulder_width
        mostly_vertical = vertical_rise >= 1.05 * horizontal_reach
        if not (high_enough and mostly_vertical):
            return False

        if confidences[elbow_index] < min_confidence:
            return True
        # 手肘可見時，要求手腕也高於手肘，以排除僅水平伸直的手臂。
        elbow_y = points[elbow_index][1]
        return wrist_y < elbow_y - 0.10 * shoulder_width

    # 左手胸前搭配右手舉高，或右手胸前搭配左手舉高，皆視為符合。
    return (
        at_chest(LEFT_WRIST)
        and raised(RIGHT_WRIST, RIGHT_ELBOW, RIGHT_SHOULDER)
    ) or (
        at_chest(RIGHT_WRIST)
        and raised(LEFT_WRIST, LEFT_ELBOW, LEFT_SHOULDER)
    )


def main(argv=None, sender=None) -> None:
    """載入模型、逐幀判斷姿勢，並將已確認告警傳送至主機。

    Args:
        argv: Optional detector command-line arguments.
        sender: Optional edge sender, primarily for integrated execution and tests.

    Returns:
        None.
    """

    # 解析使用者參數並載入 YOLO 姿勢模型。
    args = build_parser().parse_args(argv)
    if sender is None:
        sender = EdgeSender()
    model = YOLO(args.model)

    # 組合 YOLO 推論參數；使用串流模式可逐幀處理，避免一次載入完整影片。
    prediction_args = {
        "source": parse_source(args.source),
        "conf": args.confidence,
        "stream": True,
        "show": False,
        "save": args.save,
        "verbose": False,
    }
    if args.device is not None:
        prediction_args["device"] = args.device

    # matching_frames 記錄連續符合姿勢的影格數；alert_active 防止同一動作重複通報。
    window_name = "YOLOv8n Pose - press Q or ESC to quit"
    matching_frames = 0
    alert_active = False
    try:
        for result in model.predict(**prediction_args):
            # 先取得 YOLO 已畫上骨架與偵測結果的畫面。
            frame = result.plot()
            gesture_found = False

            if result.keypoints is not None and result.keypoints.conf is not None:
                # 將張量轉成 NumPy 陣列，逐一檢查畫面中的每個人。
                all_points = result.keypoints.xy.cpu().numpy()
                all_confidences = result.keypoints.conf.cpu().numpy()
                boxes = result.boxes.xyxy.cpu().numpy()

                for points, confidences, box in zip(
                    all_points, all_confidences, boxes
                ):
                    if not is_distress_gesture(
                        points, confidences, args.keypoint_confidence
                    ):
                        continue
                    gesture_found = True
                    # 對符合求助姿勢的人加上紅框與異常標籤。
                    x1, y1, x2, _ = box.astype(int)
                    cv2.rectangle(frame, (x1, y1), (x2, int(box[3])), (0, 0, 255), 3)
                    cv2.putText(
                        frame,
                        "PERSON ABNORMAL",
                        (x1, max(30, y1 - 12)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.85,
                        (0, 0, 255),
                        2,
                        cv2.LINE_AA,
                    )

            # 只有連續達到指定影格數才確認告警，以降低單幀誤判。
            matching_frames = matching_frames + 1 if gesture_found else 0
            confirmed = matching_frames >= max(1, args.hold_frames)
            if confirmed and not alert_active:
                details = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 人員異常"
                response = sender.send_human(details)
                print(json.dumps(response, ensure_ascii=False), flush=True)
                alert_active = True
            elif not gesture_found:
                # 動作解除後重設狀態，讓下一次出現時能再次通報。
                alert_active = False

            if confirmed:
                # 已確認告警時，在畫面左上角顯示醒目的提示。
                cv2.putText(
                    frame,
                    "ALERT: PERSON ABNORMAL",
                    (20, 42),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.0,
                    (0, 0, 255),
                    3,
                    cv2.LINE_AA,
                )
            cv2.imshow(window_name, frame)

            # 每次等待 1 毫秒讀取鍵盤；按 Q 或 Esc 即結束。
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    finally:
        # 無論正常離開或發生例外，都關閉 OpenCV 建立的視窗。
        cv2.destroyAllWindows()


# 只有直接執行此檔案時才啟動主程式，作為模組匯入時不會自動執行。
if __name__ == "__main__":
    main()
