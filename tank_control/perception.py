from dataclasses import dataclass
import math

DETECTION_BOX_COLOR = "#00FF00"


@dataclass(frozen=True)
class Detection:
    bbox: tuple[float, float, float, float]
    confidence: float
    class_id: int

    @property
    def area(self):
        left, top, right, bottom = self.bbox
        return (right - left) * (bottom - top)

    def as_simulator_box(self, class_name):
        return {
            "className": class_name,
            "bbox": list(self.bbox),
            "confidence": self.confidence,
            "color": DETECTION_BOX_COLOR,
            "filled": False,
            "updateBoxWhileMoving": False,
        }


class YoloDetector:
    def __init__(self, model_path, confidence):
        if not model_path.is_file():
            raise FileNotFoundError(f"Detector weights not found: {model_path}")
        from ultralytics import YOLO

        self.model = YOLO(str(model_path))
        self.confidence = confidence

    def detect(self, image):
        results = self.model(image, conf=self.confidence, verbose=False)
        detections = []
        for row in results[0].boxes.data.cpu().numpy():
            left, top, right, bottom, confidence, class_id = map(float, row[:6])
            if not all(math.isfinite(value) for value in row[:6]) or right <= left or bottom <= top:
                continue
            detections.append(Detection((left, top, right, bottom), confidence, int(class_id)))
        return detections
