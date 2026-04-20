import ctypes
import time


class MouseInput:
    @staticmethod
    def click(x, y):
        ctypes.windll.user32.SetCursorPos(int(x), int(y))
        time.sleep(0.02)
        ctypes.windll.user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.04)
        ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)
