import os
import sys
import threading
import time

from mss import mss

from keyboard_input import DirectInput
from mouse_input import MouseInput
from screen_utils import check_match, get_center_x, load_templates
from settings_store import load_settings, save_settings


class BotEngine:
    def __init__(self, log_fn=None):
        self.log_fn = log_fn or print

        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))

        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, "bot_data")
        os.makedirs(self.data_dir, exist_ok=True)

        self.db_path = os.path.join(self.data_dir, "bot_settings.json")
        self.config = load_settings(self.db_path, self.data_dir)

        self.is_testing = threading.Event()
        self.minigame_active = threading.Event()
        self.minigame_ended = threading.Event()
        self.pull_executed_in_minigame = False
        self.lock = threading.Lock()
        self.active_key = None

        self.di = DirectInput()
        self.sct = mss()
        self.mouse = MouseInput()
        self.templates = {}
        self.reload_templates()

        self._background_started = False
        self._mission_thread = None

        self.log("✅ Referans resimleri belleğe yüklendi.")

    def set_logger(self, log_fn):
        self.log_fn = log_fn or print

    def _safe_console_text(self, message):
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        try:
            return message.encode(encoding, errors="replace").decode(encoding, errors="replace")
        except Exception:
            return str(message)

    def log(self, message):
        try:
            self.log_fn(message)
        except Exception:
            try:
                print(self._safe_console_text(message))
            except Exception:
                pass

    def reload_templates(self):
        self.templates = load_templates(self.config, log_fn=self.log)
        self.log("✅ Referans resimleri belleğe yüklendi.")

    def save_settings(self):
        save_settings(self.db_path, self.config)

    def get_minigame_mode(self):
        mode = self.config.get("minigame_mode", "clever")
        if mode not in {"clever", "dumb"}:
            return "clever"
        return mode

    def start_background_workers(self):
        if self._background_started:
            return
        self._background_started = True
        threading.Thread(target=self.persistent_pull_detector, daemon=True).start()
        threading.Thread(target=self.persistent_minigame_controller, daemon=True).start()

    def start_mission(self):
        if self.is_testing.is_set():
            return
        self.is_testing.set()
        self._mission_thread = threading.Thread(target=self.bot_mission_loop, daemon=True)
        self._mission_thread.start()

    def stop_mission(self):
        self.is_testing.clear()
        self.minigame_active.clear()
        self.minigame_ended.clear()
        self.release_all()

    def release_all(self):
        try:
            with self.lock:
                if self.active_key:
                    self.di.key_up(self.active_key)
                    self.active_key = None
            time.sleep(0.02)
            self.di.key_up(self.di.SCAN_A)
            time.sleep(0.02)
            self.di.key_up(self.di.SCAN_D)
        except Exception as exc:
            self.log(f"❌ Release error: {exc}")

    def smart_click(self, x, y):
        try:
            self.mouse.click(x, y)
        except Exception as exc:
            self.log(f"❌ Click error: {exc}")

    def click_saved_point(self, key, label):
        cfg = self.config.get(key, {})
        x, y = cfg.get("x"), cfg.get("y")
        if x is None or y is None or (x == 0 and y == 0):
            self.log(f"⚠️ {label} noktası eksik, tıklama atlandı.")
            return False
        self.smart_click(x, y)
        return True

    def get_center_x(self, sct, config_key, is_fish=True):
        return get_center_x(sct, self.config, config_key, is_fish=is_fish, log_fn=self.log)

    def check_match(self, sct_instance, key):
        return check_match(sct_instance, self.config, self.templates, key, log_fn=self.log)

    def wait_for_match(self, sct_instance, key, timeout=None, interval=0.05, stable_hits=3):
        try:
            end_time = (time.time() + timeout) if timeout is not None else None
            hit_count = 0

            while self.is_testing.is_set() and (end_time is None or time.time() < end_time):
                if self.check_match(sct_instance, key):
                    hit_count += 1
                    if hit_count >= stable_hits:
                        return True
                else:
                    hit_count = 0
                time.sleep(interval)
            return False
        except Exception as exc:
            self.log(f"❌ Wait match error ({key}): {exc}")
            return False

    def persistent_pull_detector(self):
        with mss() as sct:
            while True:
                self.minigame_active.wait()

                while self.minigame_active.is_set():
                    try:
                        if self.check_match(sct, "pull_area"):
                            self.pull_executed_in_minigame = True
                            self.log("🎣 [Arka Plan - Pull Kontrolü] PULL YAZISI DETECTED! Space tuşuna basıldı.")
                            self.di.press_key(self.di.SCAN_SPACE)
                            time.sleep(0.2)
                        time.sleep(0.05)
                    except Exception as exc:
                        self.log(f"❌ [Arka Plan Hata] Pull kontrolleri yapılamadı: {exc}")
                        time.sleep(0.1)

    def persistent_minigame_controller(self):
        with mss() as sct:
            while True:
                self.minigame_active.wait()

                target_lost_since = None
                lost_timeout_sec = 2.0

                while self.minigame_active.is_set():
                    try:
                        f_x = self.get_center_x(sct, "minigame_fish_area", is_fish=True)
                        b_x = self.get_center_x(sct, "minigame_braces_area", is_fish=False)

                        mg_rect = self.config.get("minigame_fish_area", {}).get("rect")

                        if f_x is not None and b_x is not None and mg_rect:
                            target_lost_since = None
                            mode = self.get_minigame_mode()

                            if mode == "dumb":
                                # Dumb mode: keep bar center directly on fish center.
                                target_x = f_x
                            else:
                                # Clever mode: keep slight pull toward area center for stability.
                                area_center = mg_rect["left"] + (mg_rect["width"] / 2)
                                target_x = f_x + ((area_center - f_x) * 0.10)

                            diff = target_x - b_x
                            abs_diff = abs(diff)
                            target_key = self.di.SCAN_D if diff > 0 else self.di.SCAN_A

                            if self.active_key is None:
                                if abs_diff > 12:
                                    with self.lock:
                                        self.di.key_down(target_key)
                                        self.active_key = target_key
                            else:
                                if self.active_key != target_key:
                                    if abs_diff > 12:
                                        with self.lock:
                                            self.di.key_up(self.active_key)
                                            self.di.key_down(target_key)
                                            self.active_key = target_key
                                    else:
                                        with self.lock:
                                            self.di.key_up(self.active_key)
                                            self.active_key = None
                                else:
                                    if abs_diff <= 6:
                                        with self.lock:
                                            self.di.key_up(self.active_key)
                                            self.active_key = None
                        else:
                            if self.active_key is not None:
                                with self.lock:
                                    self.di.key_up(self.active_key)
                                    self.active_key = None

                            now = time.time()
                            if target_lost_since is None:
                                target_lost_since = now

                            if now - target_lost_since >= lost_timeout_sec:
                                self.log("ℹ️ [Arka Plan - Minigame] Balık barı 2 saniye boyunca tespit edilemedi. Oyun bitti olarak işaretlendi.")
                                self.release_all()
                                self.minigame_ended.set()
                                break

                        time.sleep(0.01)
                    except Exception as exc:
                        self.log(f"❌ [Arka Plan Hata] Minigame Controller patladı: {exc}")
                        time.sleep(0.1)

                if self.active_key is not None:
                    with self.lock:
                        self.di.key_up(self.active_key)
                        self.active_key = None

    def bot_mission_loop(self):
        try:
            with mss() as sct:
                while self.is_testing.is_set():
                    fish_cfg = self.config.get("bait_point", {})
                    fx, fy = fish_cfg.get("x"), fish_cfg.get("y")
                    if fx is None or fy is None:
                        self.log("❌ [HATA - ADIM 1] BAIT POINT (Olta atma noktası) eksik! Bot bekliyor...")
                        time.sleep(0.5)
                        continue

                    self.log("🎣 [ADIM 1] Olta atılıyor... (Noktaya tıklandı)")
                    self.smart_click(fx, fy)
                    time.sleep(0.2)
                    self.smart_click(fx, fy)

                    self.log("⏳ [ADIM 2] Balığın vurması (STRIKE) bekleniyor...")
                    strike_wait_start = time.time()
                    while self.is_testing.is_set():
                        if time.time() - strike_wait_start > 5.0:
                            self.log("⚠️ 5 saniye geçti, lag önlemi için butonlara tıklanıyor...")
                            self.click_saved_point("take_item_point", "TAKE ITEM")
                            time.sleep(0.2)
                            if not self.check_match(sct, "strike_area"):
                                self.click_saved_point("take_fish_point", "TAKE FISH")
                                time.sleep(0.2)
                                if not self.check_match(sct, "strike_area"):
                                    self.click_saved_point("bait_point", "BAIT POINT")
                                    time.sleep(0.2)
                            strike_wait_start = time.time()

                        if self.check_match(sct, "strike_area"):
                            self.log("⚡ [ADIM 2] STRIKE DETECTED (Balık Vurdu)! SPACE tuşuna basıldı.")
                            time.sleep(0.1)
                            self.di.press_key(self.di.SCAN_SPACE)

                            self.log("⏳ [ADIM 3] Minigame (Oyun) veya ITEM düşmesi bekleniyor (Maks 2.5 sn)...")
                            minigame_started = False
                            item_dropped = False
                            wait_start = time.time()
                            take_item_area_rect = self.config.get("take_item_area", {}).get("rect")

                            while time.time() - wait_start < 2.5 and self.is_testing.is_set():
                                if take_item_area_rect and self.check_match(sct, "take_item_area"):
                                    item_dropped = True
                                    self.log("ℹ️ [ADIM 3] Ekranda ITEM menüsü tespit edildi!")
                                    break

                                f_x_start = self.get_center_x(sct, "minigame_fish_area", is_fish=True)
                                b_x_start = self.get_center_x(sct, "minigame_braces_area", is_fish=False)

                                if f_x_start is not None and b_x_start is not None:
                                    minigame_started = True
                                    self.log(f"ℹ️ [ADIM 3] Balık ve Bar Bulundu (Fish: {f_x_start}, Bar: {b_x_start}) -> Minigame teyit edildi!")
                                    break

                                time.sleep(0.05)

                            if item_dropped:
                                self.log("🎁 [ADIM 3] TAKE ITEM AREA DETECTED! (Minigamesiz direkt kutu/item düştü)")
                                time.sleep(0.2)
                                self.click_saved_point("take_item_point", "TAKE ITEM")
                                self.log("✅ [ADIM 3] TAKE ITEM butonuna tıklandı!")
                                time.sleep(0.2)
                                break

                            if not minigame_started:
                                self.log("❌ [HATA - ADIM 3] 2.5 saniye geçti. Minigame başlamadı ve ITEM düşmedi! (Ekranda bir şey çıkmadı)")
                                self.log("🔄 Başa sarılıyor...")
                                break

                            self.log("🎮 [ADIM 4] MINIGAME BAŞLADI! Arka plan dinleyicileri (Controller) devrede.")
                            self.pull_executed_in_minigame = False
                            self.minigame_active.set()
                            self.minigame_ended.clear()

                            minigame_wait_started = time.time()
                            self.log("⏱️ [ADIM 4] Minigame oynanıyor... (Güvenlik limiti: 45 saniye)")
                            while self.is_testing.is_set() and not self.minigame_ended.is_set():
                                if time.time() - minigame_wait_started > 45:
                                    self.log("❌ [HATA - ADIM 4] Minigame takıldı! 45 saniye güvenlik limiti aşıldı (Timeout).")
                                    self.log("🔄 Döngü resetleniyor...")
                                    self.minigame_ended.set()
                                    break
                                time.sleep(0.05)

                            self.log("🏁 [ADIM 5] Minigame tamamlandı. Tuşlar bırakıldı.")
                            self.minigame_active.clear()
                            self.release_all()

                            take_fish_area_rect = self.config.get("take_fish_area", {}).get("rect")

                            if not take_fish_area_rect:
                                self.log("⚠️ [UYARI] 'Take Fish Area' koordinatları seçilmemiş! Loot arama atlandı.")
                                break

                            self.log("👀 [ADIM 5] Balık lootu (TAKE FISH AREA) bekleniyor (Maks 1.0 sn)...")
                            loot_timeout = time.time() + 1.0
                            loot_handled = False

                            while self.is_testing.is_set() and time.time() < loot_timeout:
                                if self.check_match(sct, "take_fish_area"):
                                    self.log("🐟 [ADIM 5] TAKE FISH AREA DETECTED! (Balık göründü)")
                                    time.sleep(0.2)
                                    self.click_saved_point("take_fish_point", "TAKE FISH")
                                    self.log("✅ [ADIM 5] TAKE FISH butonuna tıklandı!")
                                    loot_handled = True
                                    break

                                time.sleep(0.05)

                            if not loot_handled:
                                self.log("❌ [HATA - ADIM 5] 1.0 saniye sınırı doldu ancak ekranda balık (Take Fish) penceresi tespit edilemedi! İptal ediliyor.")
                            else:
                                self.log("✅ [BAŞARILI] İşlem tamam, yeni döngü için kısaca dinlenip başa dönülüyor...")
                                time.sleep(0.2)

                            break

                        time.sleep(0.01)
        except Exception as exc:
            self.log(f"❌ [KIRITIK HATA] Bot döngüsü çöktü: {exc}")
