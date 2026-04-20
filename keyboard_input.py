import ctypes
import time


class DirectInput:
    SCAN_SPACE = 0x39
    SCAN_A = 0x1E
    SCAN_D = 0x20

    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_SCANCODE = 0x0008

    @staticmethod
    def press_key(scan_code):
        ctypes.windll.user32.keybd_event(0, scan_code, DirectInput.KEYEVENTF_SCANCODE, 0)
        time.sleep(0.05)
        ctypes.windll.user32.keybd_event(0, scan_code, DirectInput.KEYEVENTF_SCANCODE | DirectInput.KEYEVENTF_KEYUP, 0)

    @staticmethod
    def key_down(scan_code):
        ctypes.windll.user32.keybd_event(0, scan_code, DirectInput.KEYEVENTF_SCANCODE, 0)

    @staticmethod
    def key_up(scan_code):
        ctypes.windll.user32.keybd_event(0, scan_code, DirectInput.KEYEVENTF_SCANCODE | DirectInput.KEYEVENTF_KEYUP, 0)
