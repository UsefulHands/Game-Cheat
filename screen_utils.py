import cv2
import numpy as np
import os


def load_templates(config, log_fn=None):
    templates = {}
    for key, conf in config.items():
        if "path" in conf:
            path = conf["path"]
            if not os.path.exists(path):
                continue

            try:
                raw = np.fromfile(path, dtype=np.uint8)
                if raw.size == 0:
                    if log_fn:
                        log_fn(f"⚠️ Template boş dosya: {key} -> {path}")
                    continue

                image = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)
                if image is not None:
                    templates[key] = image
                elif log_fn:
                    log_fn(f"⚠️ Template decode edilemedi: {key} -> {path}")
            except Exception as exc:
                if log_fn:
                    log_fn(f"⚠️ Template okunamadı: {key} -> {path} ({exc})")
    return templates


def get_center_x(sct, config, config_key, is_fish=True, log_fn=None):
    try:
        conf = config.get(config_key)
        if not conf or not conf.get("rect"):
            return None

        rect = conf["rect"]
        image = sct.grab(rect)
        frame = cv2.cvtColor(np.array(image), cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        if is_fish:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            _, mask_gray = cv2.threshold(gray, 75, 255, cv2.THRESH_BINARY_INV)
            mask_green = cv2.inRange(hsv, np.array([35, 30, 30]), np.array([95, 255, 255]))
            mask = cv2.bitwise_or(mask_gray, mask_green)
        else:
            mask = cv2.inRange(hsv, np.array([35, 110, 110]), np.array([90, 255, 255]))

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            contour = max(contours, key=cv2.contourArea)
            if cv2.contourArea(contour) > 10:
                mx, _, mw, _ = cv2.boundingRect(contour)
                return rect["left"] + mx + (mw // 2)
        return None
    except Exception as exc:
        if log_fn:
            log_fn(f"❌ Get center error ({config_key}): {exc}")
        return None


def check_match(sct_instance, config, templates, key, log_fn=None):
    try:
        conf = config.get(key)
        if not conf or not conf.get("rect"):
            return False

        template = templates.get(key)
        if template is None:
            return False

        screenshot = np.array(sct_instance.grab(conf["rect"]))
        gray_frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2GRAY)
        result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, _ = cv2.minMaxLoc(result)

        threshold_map = {
            "pull_area": 0.65,
            "take_fish_area": 0.68,
            "take_item_area": 0.68,
        }
        threshold = threshold_map.get(key, 0.72)

        if max_val > 0.5 and log_fn:
            log_fn(f"🔍 {key.upper()} Match: {max_val:.2f} (Threshold: {threshold})")

        return max_val >= threshold
    except Exception as exc:
        if log_fn:
            log_fn(f"❌ Check match error ({key}): {exc}")
        return False
