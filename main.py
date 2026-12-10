import tkinter as tk
from tkinter import messagebox
import time
import threading

import cv2
import mss
import numpy as np
from PIL import Image, ImageTk
import pyautogui

try:
    import keyboard
except Exception:
    keyboard = None


class SnowPilotApp:
    """Экспериментальный визуальный автопилот по экранному изображению."""

    def __init__(self, root):
        self.root = root
        self.root.title("GreenTech SnowPilot — Автопилот")
        self.root.geometry("790x700")
        self.root.minsize(700, 620)
        self.root.configure(bg="#111827")

        self.sct = mss.mss()
        self.running = True
        self.autopilot = False
        self.start_at = 0.0
        self.preview_image = None
        self.held_keys = set()
        self.last_hotkey_state = False
        self.last_detection = 0.0

        self.roi_x = tk.StringVar(value="0")
        self.roi_y = tk.StringVar(value="0")
        self.roi_w = tk.StringVar(value="800")
        self.roi_h = tk.StringVar(value="600")
        self.hue = tk.IntVar(value=0)
        self.hue_tolerance = tk.IntVar(value=12)
        self.min_saturation = tk.IntVar(value=100)
        self.min_value = tk.IntVar(value=80)
        self.deadzone = tk.IntVar(value=35)
        self.near_area = tk.IntVar(value=35)

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._tick()

    def _build_ui(self):
        self.root.configure(bg="#111827")
        header = tk.Frame(self.root, bg="#0b1220", padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🚜 GREENTECH / SNOWPILOT",
                 bg="#0b1220", fg="#f9fafb",
                 font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(header, text="Экспериментальный автопилот по изображению чекпоинта",
                 bg="#0b1220", fg="#9ca3af").pack(anchor="w")

        controls = tk.Frame(self.root, bg="#111827", padx=14, pady=10)
        controls.pack(fill="x")
        tk.Label(controls, text="Область захвата: X, Y, ширина, высота",
                 bg="#111827", fg="#d1d5db").grid(row=0, column=0, columnspan=8, sticky="w")
        for col, (label, var) in enumerate([
            ("X", self.roi_x), ("Y", self.roi_y),
            ("W", self.roi_w), ("H", self.roi_h)
        ]):
            tk.Label(controls, text=label, bg="#111827", fg="#9ca3af").grid(
                row=1, column=col * 2, sticky="w", padx=(0, 4))
            tk.Entry(controls, textvariable=var, width=8, bg="#1f2937",
                     fg="#f9fafb", insertbackground="white", relief="flat").grid(
                row=1, column=col * 2 + 1, padx=(0, 12), ipady=4)

        tk.Label(controls, text="Настройка распознавания красной зоны (HSV)",
                 bg="#111827", fg="#d1d5db").grid(row=2, column=0, columnspan=8,
                                                  sticky="w", pady=(12, 2))
        self._scale(controls, "Оттенок", self.hue, 0, 179, 3)
        self._scale(controls, "Допуск оттенка", self.hue_tolerance, 1, 40, 4)
        self._scale(controls, "Мин. насыщенность", self.min_saturation, 0, 255, 5)
        self._scale(controls, "Мин. яркость", self.min_value, 0, 255, 6)

        tk.Label(controls, text="Поведение автопилота (эвристики, требуют настройки)",
                 bg="#111827", fg="#d1d5db").grid(row=7, column=0, columnspan=8,
                                                  sticky="w", pady=(12, 2))
        self._scale(controls, "Мёртвая зона поворота, px", self.deadzone, 5, 150, 8)
        self._scale(controls, "Порог близости по площади, %", self.near_area, 5, 80, 9)

        actions = tk.Frame(self.root, bg="#111827", padx=14, pady=8)
        actions.pack(fill="x")
        tk.Button(actions, text="▶ Запустить автопилот", command=self._arm,
                  bg="#15803d", fg="white", relief="flat", padx=12, pady=7).pack(side="left")
        tk.Button(actions, text="■ АВАРИЙНЫЙ СТОП", command=self._stop,
                  bg="#b91c1c", fg="white", relief="flat", padx=12, pady=7).pack(side="left", padx=8)
        tk.Button(actions, text="Применить область", command=self._validate_region,
                  bg="#2563eb", fg="white", relief="flat", padx=12, pady=7).pack(side="left")

        self.status = tk.Label(self.root, text="⏸ Автопилот выключен",
                               bg="#111827", fg="#fbbf24",
                               font=("Segoe UI", 11, "bold"))
        self.status.pack(anchor="w", padx=16, pady=(4, 2))
        self.direction = tk.Label(self.root, text="ОЖИДАНИЕ",
                                  bg="#111827", fg="#34d399",
                                  font=("Segoe UI", 23, "bold"))
        self.direction.pack(anchor="w", padx=16)
        self.details = tk.Label(self.root, text="Клавиши: W — газ, S — тормоз/назад, A/D — поворот",
                                bg="#111827", fg="#9ca3af",
                                font=("Segoe UI", 9))
        self.details.pack(anchor="w", padx=16, pady=(0, 8))
        self.preview = tk.Label(self.root, bg="#030712", text="Предпросмотр захвата",
                                fg="#6b7280", height=12)
        self.preview.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        tk.Label(self.root,
                 text="⚠ Перед запуском переключись в игру. F8 — аварийная остановка. Не оставляй без присмотра.",
                 bg="#0b1220", fg="#fbbf24", font=("Segoe UI", 8), pady=8).pack(fill="x", side="bottom")

    def _scale(self, parent, label, variable, low, high, row):
        tk.Label(parent, text=label, bg="#111827", fg="#9ca3af").grid(
            row=row, column=0, sticky="w")
        tk.Scale(parent, from_=low, to=high, orient="horizontal",
                 variable=variable, length=500, showvalue=True,
                 bg="#111827", fg="#e5e7eb", troughcolor="#374151",
                 highlightthickness=0, bd=0).grid(
            row=row, column=1, columnspan=7, sticky="w")

    def _region(self):
        x, y, w, h = (int(v.get()) for v in
                      (self.roi_x, self.roi_y, self.roi_w, self.roi_h))
        if x < 0 or y < 0 or w < 80 or h < 80:
            raise ValueError("Координаты должны быть неотрицательными, размер — не менее 80×80.")
        return {"left": x, "top": y, "width": w, "height": h}

    def _validate_region(self):
        try:
            self._region()
            self.status.config(text="✅ Область захвата применена", fg="#34d399")
        except Exception as exc:
            messagebox.showerror("Ошибка области", str(exc))

    def _arm(self):
        if self.autopilot:
            return
        try:
            self._region()
        except Exception as exc:
            messagebox.showerror("Неверная область", str(exc))
            return
        if not messagebox.askyesno(
            "Запуск автопилота",
            "Убедись, что игра открыта, снегоуборщик находится в безопасном месте, "
            "а область захвата настроена правильно. Через 5 секунд начнётся управление. Продолжить?"
        ):
            return
        self._release_keys()
        self.start_at = time.monotonic() + 5.0
        self.status.config(text="⏳ Переключись в окно игры — запуск через 5 секунд",
                           fg="#fbbf24")

    def _stop(self):
        self.autopilot = False
        self.start_at = 0.0
        self._release_keys()
        self.status.config(text="🛑 Аварийная остановка — все клавиши отпущены",
                           fg="#f87171")
        self.direction.config(text="ОСТАНОВЛЕН")

    def _release_keys(self):
        for key in list(self.held_keys):
            try:
                pyautogui.keyUp(key)
            except Exception:
                pass
        self.held_keys.clear()

    def _set_keys(self, wanted):
        for key in self.held_keys - wanted:
            pyautogui.keyUp(key)
        for key in wanted - self.held_keys:
            pyautogui.keyDown(key)
        self.held_keys = set(wanted)

    def _tick(self):
        if not self.running:
            return
        try:
            if keyboard is not None:
                try:
                    pressed = keyboard.is_pressed("f8")
                    if pressed and not self.last_hotkey_state:
                        self._stop()
                    self.last_hotkey_state = pressed
                except Exception:
                    pass

            if self.start_at and time.monotonic() >= self.start_at:
                self.start_at = 0.0
                self.autopilot = True
                self.status.config(text="🟢 Автопилот активен — F8 или кнопка для остановки",
                                   fg="#34d399")

            self._capture_and_detect()
        except pyautogui.FailSafeException:
            self._stop()
            self.status.config(text="🛑 Остановлено защитой PyAutoGUI (курсор в углу экрана)",
                               fg="#f87171")
        except Exception as exc:
            self._release_keys()
            self.autopilot = False
            self.status.config(text=f"Ошибка: {exc}", fg="#f87171")
        self.root.after(100, self._tick)

    def _red_mask(self, hsv):
        hue, tol = self.hue.get(), self.hue_tolerance.get()
        sat, val = self.min_saturation.get(), self.min_value.get()
        low, high = hue - tol, hue + tol
        if low < 0 or high > 179:
            a = cv2.inRange(hsv, np.array([max(0, low), sat, val]),
                            np.array([min(179, high), 255, 255]))
            if low < 0:
                b = cv2.inRange(hsv, np.array([180 + low, sat, val]),
                                np.array([179, 255, 255]))
            else:
                b = cv2.inRange(hsv, np.array([0, sat, val]),
                                np.array([high - 180, 255, 255]))
            mask = cv2.bitwise_or(a, b)
        else:
            mask = cv2.inRange(hsv, np.array([low, sat, val]),
                               np.array([high, 255, 255]))
        mask = cv2.medianBlur(mask, 5)
        return cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                                np.ones((9, 9), np.uint8))

    def _capture_and_detect(self):
        region = self._region()
        frame = np.array(self.sct.grab(region))[:, :, :3]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = self._red_mask(hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        contours = [c for c in contours if cv2.contourArea(c) >= 500]
        display = frame.copy()
        cx, cy = region["width"] // 2, region["height"] // 2
        cv2.drawMarker(display, (cx, cy), (255, 255, 255),
                       cv2.MARKER_CROSS, 18, 1)

        if not contours:
            self.direction.config(text="ЧЕКПОИНТ НЕ НАЙДЕН")
            self.details.config(text="Управление остановлено до повторного обнаружения цели")
            if self.autopilot:
                self._release_keys()
                self.status.config(text="⚠ Цель потеряна — клавиши отпущены",
                                   fg="#fbbf24")
            self._show_preview(display)
            return

        contour = max(contours, key=cv2.contourArea)
        moments = cv2.moments(contour)
        if not moments["m00"]:
            self._release_keys()
            self._show_preview(display)
            return
        px = int(moments["m10"] / moments["m00"])
        py = int(moments["m01"] / moments["m00"])
        dx, dy = px - cx, py - cy
        area_pct = cv2.contourArea(contour) / float(region["width"] * region["height"]) * 100
        cv2.drawContours(display, [contour], -1, (0, 255, 0), 2)
        cv2.circle(display, (px, py), 7, (255, 255, 255), 2)

        steer = "D" if dx > self.deadzone.get() else "A" if dx < -self.deadzone.get() else None
        if self.autopilot:
            # Цель справа — поворот вправо; слева — влево.
            # При большой площади красной зоны сбрасываем газ и кратко используем тормоз.
            if area_pct >= self.near_area.get():
                wanted = {"s"}
            else:
                wanted = {"w"}
                if steer:
                    wanted.add(steer.lower())
            self._set_keys(wanted)
            self.status.config(text="🟢 Автопилот управляет клавишами",
                               fg="#34d399")
        else:
            wanted = set()
            self.direction.config(text="ГОТОВ К ЗАПУСКУ")

        steer_text = "ПРЯМО" if not steer else ("ВПРАВО" if steer == "D" else "ВЛЕВО")
        self.details.config(
            text=f"Коррекция: {steer_text} • Смещение X: {dx:+d}px • Площадь: {area_pct:.1f}% • Y: {dy:+d}px"
        )
        if self.autopilot:
            self.direction.config(text=f"РУЛЬ: {steer_text}  |  {'ТОРМОЗ' if area_pct >= self.near_area.get() else 'ГАЗ'}")
        self._show_preview(display)

    def _show_preview(self, display):
        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        image.thumbnail((740, 330))
        self.preview_image = ImageTk.PhotoImage(image)
        self.preview.config(image=self.preview_image, text="")

    def _close(self):
        self.running = False
        self.autopilot = False
        self._release_keys()
        try:
            self.sct.close()
        finally:
            self.root.destroy()


if __name__ == "__main__":
    pyautogui.PAUSE = 0
    root = tk.Tk()
    app = SnowPilotApp(root)
    root.mainloop()
