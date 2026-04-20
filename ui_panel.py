import cv2
import numpy as np
import os
import time
import tkinter as tk
from PIL import Image, ImageTk
from tkinter import ttk
from mss import mss

from settings_store import load_settings


class BotControlPanel:
    def __init__(self, engine):
        self.engine = engine
        self.engine.set_logger(self.log)

        self.root = tk.Tk()
        self.root.title("Bot Mission Control")
        self.root.geometry("665x190")
        self.root.attributes("-topmost", True)

        self.freeze_window = None
        self.frozen_img_cv = None
        self.frozen_img_tk = None
        self.canvas = None
        self.sel_x1 = 0
        self.sel_y1 = 0
        self.rect_id = None
        self.log_lines = []
        self.log_max_lines = 500
        self.button_refs = {}
        self.mode_button_refs = {}
        self.selectable_keys = {
            "strike_area",
            "pull_area",
            "take_fish_area",
            "take_item_area",
            "minigame_fish_area",
            "minigame_braces_area",
            "bait_point",
            "take_fish_point",
            "take_item_point",
        }

        self.create_widgets()
        self.engine.start_background_workers()
        self.root.bind_all("<KeyPress-1>", lambda event: self.start_mission())
        self.root.bind_all("<KeyPress-2>", lambda event: self.stop_mission())
        self.root.bind_all("<KeyPress-3>", lambda event: self.freeze_screen())
        self.root.bind_all("<KeyPress-4>", lambda event: self.unfreeze_screen())
        self.root.focus_force()
        self.root.after(1000, self.sync_button_states)

    def create_widgets(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        self.main_frame = ttk.Frame(self.root, padding="8")
        self.main_frame.grid(row=0, column=0, sticky="nsew")
        for index in range(6):
            self.main_frame.columnconfigure(index, weight=0)

        ttk.Label(self.main_frame, text="DIRECT INPUT ENGINE", font=("Arial", 8, "bold")).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 2))
        ttk.Label(self.main_frame, text="1: Başlat  |  2: Durdur  |  3: Ekranı Dondur  |  4: Ekranı Çöz", anchor="w", font=("Arial", 7)).grid(row=1, column=0, columnspan=6, sticky="w", pady=(0, 2))

        area_buttons = [
            ("strike_area", "Strike A", lambda: self.set_mode("strike_area", "rect")),
            ("pull_area", "Pull A", lambda: self.set_mode("pull_area", "rect")),
            ("take_fish_area", "Take Fish A", lambda: self.set_mode("take_fish_area", "rect")),
            ("take_item_area", "Take Item A", lambda: self.set_mode("take_item_area", "rect")),
            ("minigame_fish_area", "Fish A", lambda: self.set_mode("minigame_fish_area", "rect")),
            ("minigame_braces_area", "Bar A", lambda: self.set_mode("minigame_braces_area", "rect")),
        ]

        point_buttons = [
            ("bait_point", "Bait P", lambda: self.set_mode("bait_point", "point")),
            ("take_fish_point", "Take Fish P", lambda: self.set_mode("take_fish_point", "point")),
            ("take_item_point", "Take Item P", lambda: self.set_mode("take_item_point", "point")),
        ]

        mode_buttons = [
            ("clever", "Clever Mode"),
            ("dumb", "Dumb Mode"),
        ]

        for index, (config_key, label, command) in enumerate(area_buttons):
            button = tk.Button(
                self.main_frame,
                text=label,
                command=command,
                width=12,
                relief="raised",
                bd=1,
                fg="white",
                activeforeground="white",
            )
            button.grid(row=2, column=index, sticky="w", padx=1, pady=0)
            self.button_refs[config_key] = button

        for index, (config_key, label, command) in enumerate(point_buttons):
            button = tk.Button(
                self.main_frame,
                text=label,
                command=command,
                width=12,
                relief="raised",
                bd=1,
                fg="white",
                activeforeground="white",
            )
            button.grid(row=3, column=index, sticky="w", padx=1, pady=0)
            self.button_refs[config_key] = button

        for index, (mode_value, label) in enumerate(mode_buttons):
            button = tk.Button(
                self.main_frame,
                text=label,
                command=lambda selected_mode=mode_value: self.set_minigame_mode(selected_mode),
                width=12,
                relief="raised",
                bd=1,
                fg="white",
                activeforeground="white",
            )
            button.grid(row=3, column=3 + index, sticky="w", padx=1, pady=0)
            self.mode_button_refs[mode_value] = button

        self.refresh_button_colors()
        self.refresh_mode_button_colors()

        self.log_text = tk.Text(self.root, height=3, font=("Consolas", 8), bg="#121212", fg="#00ff00", wrap="none")
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=6, pady=(0, 6))
        self.log_text.configure(state="disabled")
        self.log_text.bind("<MouseWheel>", self._on_log_mousewheel)

    def log(self, message):
        try:
            self.root.after(0, self._log_insert, message)
        except Exception:
            print(message)

    def _log_insert(self, message):
        try:
            self.log_lines.append(f"[{time.strftime('%H:%M:%S')}] {message}")
            if len(self.log_lines) > self.log_max_lines:
                self.log_lines = self.log_lines[-self.log_max_lines:]

            self.log_text.configure(state="normal")
            self.log_text.delete("1.0", tk.END)
            self.log_text.insert(tk.END, "\n".join(self.log_lines))
            self.log_text.see(tk.END)
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    def _on_log_mousewheel(self, event):
        try:
            self.log_text.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        except Exception:
            return None

    def _button_color(self, key):
        conf = self.engine.config.get(key, {})
        if conf.get("isSelected"):
            return {"bg": "#2e8b57", "activebackground": "#256f46"}
        return {"bg": "#6b6b6b", "activebackground": "#5a5a5a"}

    def refresh_button_colors(self):
        for key, button in self.button_refs.items():
            if key in self.selectable_keys:
                colors = self._button_color(key)
                button.configure(
                    bg=colors["bg"],
                    activebackground=colors["activebackground"],
                    disabledforeground="#ffffff",
                )

    def refresh_mode_button_colors(self):
        active_mode = self.engine.config.get("minigame_mode", "clever")
        if active_mode not in self.mode_button_refs:
            active_mode = "clever"

        for mode, button in self.mode_button_refs.items():
            is_active = mode == active_mode
            button.configure(
                bg="#2e8b57" if is_active else "#6b6b6b",
                activebackground="#256f46" if is_active else "#5a5a5a",
                disabledforeground="#ffffff",
            )

    def sync_button_states(self):
        try:
            self.engine.config = load_settings(self.engine.db_path, self.engine.data_dir)
            self.refresh_button_colors()
            self.refresh_mode_button_colors()
        finally:
            self.root.after(1000, self.sync_button_states)

    def set_minigame_mode(self, mode):
        if mode not in {"clever", "dumb"}:
            return
        self.engine.config["minigame_mode"] = mode
        self.engine.save_settings()
        self.refresh_mode_button_colors()
        mode_label = "Clever Mode" if mode == "clever" else "Dumb Mode"
        self.log(f"🎮 Minigame modu değiştirildi: {mode_label}")

    def freeze_screen(self):
        if self.freeze_window:
            return
        try:
            with mss() as sct:
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                self.frozen_img_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)

                self.freeze_window = tk.Toplevel(self.root)
                self.freeze_window.attributes("-fullscreen", True)
                self.freeze_window.attributes("-topmost", False)
                self.root.attributes("-topmost", True)
                self.frozen_img_tk = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(self.frozen_img_cv, cv2.COLOR_BGR2RGB)))
                self.canvas = tk.Canvas(self.freeze_window, highlightthickness=0)
                self.canvas.pack(fill="both", expand=True)
                self.canvas.create_image(0, 0, anchor="nw", image=self.frozen_img_tk)
        except Exception as exc:
            self.log(f"❌ Freeze error: {exc}")

    def unfreeze_screen(self):
        if self.freeze_window:
            self.freeze_window.destroy()
            self.freeze_window = None

    def set_mode(self, key, mode_type):
        if not self.freeze_window:
            return

        self.canvas.unbind("<Button-1>")
        self.canvas.unbind("<B1-Motion>")
        self.canvas.unbind("<ButtonRelease-1>")

        if mode_type == "rect":
            self.canvas.bind("<Button-1>", self.on_rect_start)
            self.canvas.bind("<B1-Motion>", self.on_rect_drag)
            self.canvas.bind("<ButtonRelease-1>", lambda event, selected_key=key: self.on_rect_end(event, selected_key))
        else:
            self.canvas.bind("<Button-1>", lambda event, selected_key=key: self.on_point_click(event, selected_key))

    def on_rect_start(self, event):
        self.sel_x1, self.sel_y1 = event.x, event.y
        self.rect_id = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="red", width=2)

    def on_rect_drag(self, event):
        self.canvas.coords(self.rect_id, self.sel_x1, self.sel_y1, event.x, event.y)

    def on_rect_end(self, event, key):
        try:
            x, y = min(self.sel_x1, event.x), min(self.sel_y1, event.y)
            w, h = abs(self.sel_x1 - event.x), abs(self.sel_y1 - event.y)
            if w > 2 and h > 2:
                if key not in self.engine.config:
                    self.engine.config[key] = {}
                self.engine.config[key]["rect"] = {"top": int(y), "left": int(x), "width": int(w), "height": int(h)}

                self.engine.save_settings()

                if "path" in self.engine.config[key]:
                    try:
                        roi = self.frozen_img_cv[y:y + h, x:x + w]
                        if roi.size > 0:
                            out_path = self.engine.config[key]["path"]
                            gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                            os.makedirs(os.path.dirname(out_path), exist_ok=True)

                            ok, encoded = cv2.imencode(".png", gray_roi)
                            if not ok or encoded is None:
                                raise RuntimeError("PNG encode başarısız")

                            encoded.tofile(out_path)
                            if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
                                raise RuntimeError("PNG dosyası oluşturulamadı")

                            self.engine.reload_templates()
                    except Exception as image_exc:
                        self.log(f"⚠️ Resim kaydedilemedi (ama koordinat JSON'a yazıldı!): {image_exc}")

                self.engine.config[key]["isSelected"] = True
                self.engine.save_settings()
                self.refresh_button_colors()

                self.log(f"✅ {key.upper()} alanı kaydedildi.")
                self.unfreeze_screen()
        except Exception as exc:
            self.log(f"❌ Rect save fail: {exc}")

    def on_point_click(self, event, key):
        try:
            if key not in self.engine.config:
                self.engine.config[key] = {}
            self.engine.config[key]["x"], self.engine.config[key]["y"] = int(event.x), int(event.y)
            self.engine.config[key]["isSelected"] = True
            self.engine.save_settings()
            self.refresh_button_colors()
            self.log(f"✅ {key.upper()} noktası kaydedildi.")
            self.unfreeze_screen()
        except Exception as exc:
            self.log(f"❌ Point save fail: {exc}")

    def toggle_test(self):
        if not self.engine.is_testing.is_set():
            self.engine.start_mission()
        else:
            self.engine.stop_mission()

    def start_mission(self):
        self.engine.start_mission()

    def stop_mission(self):
        self.engine.stop_mission()
