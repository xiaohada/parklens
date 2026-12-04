import unittest

from PIL import Image

from app.vision import center_shift, detect, iou, static_candidates, synthetic_detections


class VisionTests(unittest.TestCase):
    def test_iou_and_shift(self):
        a = {"x1": 0, "y1": 0, "x2": 10, "y2": 10}
        b = {"x1": 2, "y1": 0, "x2": 12, "y2": 10}
        self.assertAlmostEqual(iou(a, b), 8 / 12)
        self.assertAlmostEqual(center_shift(a, b), 2.0)

    def test_static_candidate_matches_same_label(self):
        a = [{"x1": 0, "y1": 0, "x2": 10, "y2": 10, "conf": 0.9, "label": "bike"}]
        b = [{"x1": 3, "y1": 0, "x2": 13, "y2": 10, "conf": 0.8, "label": "bike"}]
        found = static_candidates(a, b, shift_px=5)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["verdict"], "static-candidate")

    def test_static_candidate_rejects_motion(self):
        a = [{"x1": 0, "y1": 0, "x2": 10, "y2": 10, "conf": 0.9, "label": "bike"}]
        b = [{"x1": 40, "y1": 0, "x2": 50, "y2": 10, "conf": 0.8, "label": "bike"}]
        self.assertEqual(static_candidates(a, b, shift_px=5), [])

    def test_synthetic_detections_are_deterministic(self):
        img = Image.new("RGB", (320, 240), "white")
        a = synthetic_detections(img, 0.25)
        b = synthetic_detections(img, 0.25)
        self.assertEqual(a, b)

    def test_detect_falls_back_to_demo_mode(self):
        img = Image.new("RGB", (320, 240), "white")
        _, mode = detect(img, 0.25, "does-not-exist.pt")
        self.assertEqual(mode, "demo-synthetic")

    def test_z_onnx_model_detections(self):
        from pathlib import Path

        frame = Path(__file__).resolve().parent.parent / "docs" / "demo_frame_a.png"
        img = Image.open(frame)
        boxes, mode = detect(img, 0.0001)
        self.assertEqual(mode, "yolo")
        self.assertEqual(len(boxes), 17)
        self.assertEqual(boxes[0]["label"], "non-motor")
        self.assertLess(boxes[0]["conf"], 0.01)


if __name__ == "__main__":
    unittest.main()
