import tkinter as tk
from tkinter import ttk, messagebox
import time

import cv2
import mss
import numpy as np
from PIL import Image, ImageTk


class SnowPilotApp:
    def __init__(self, root):
        self.root = root
        self.root.title("GreenTech SnowPilot")
        self.root.geometry("760x590")
        self.root.minsize(680, 520)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#111827")

        self.sct = mss.mss()
        self.running = True
        self.last_frame = None
        self.preview_image = None

        self.roi_x = tk.StringVar(value="0")
        self.roi_y = tk.StringVar(value="0")
        self.roi_w = tk.StringVar(value="800")
        self.roi_h = tk.StringVar(value="600")
        self.hue = tk.IntVar(value=0)
        self.hue_tolerance = tk.IntVar(value=12)
        self.min_saturation = tk.IntVar(value=100)
        self.min_value = tk.IntVar(value=100)

        self._build_ui()
        self._tick()
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabel", background="#111827", foreground="#e5e7eb")
        style.configure("TButton", padding=6)
        style.configure("TFrame", background="#111827")

        header = tk.Frame(self.root, bg="#0b1220", padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="GREENTECH  /  SNOWPILOT", bg="#0b1220",
                 fg="#f9fafb", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(header, text="Visual checkpoint tracker • informational overlay",
                 bg="#0b1220", fg="#9ca3af", font=("Segoe UI", 9)).pack(anchor="w")

        controls = tk.Frame(self.root, bg="#111827", padx=14, pady=10)
        controls.pack(fill="x")

        tk.Label(controls, text="Screen region (left, top, width, height)",
                 bg="#111827", fg="#d1d5db").grid(row=0, column=0, columnspan=8, sticky="w")
        fields = [("X", self.roi_x), ("Y", self.roi_y),
                  ("W", self.roi_w), ("H", self.roi_h)]
        for col, (label, var) in enumerate(fields):
            tk.Label(controls, text=label, bg="#111827", fg="#9ca3af").grid(
                row=1, column=col * 2, sticky="w", padx=(0, 4))
            tk.Entry(controls, textvariable=var, width=8, bg="#1f2937",
                     fg="#f9fafb", insertbackground="white", relief="flat").grid(
                row=1, column=col * 2 + 1, padx=(0, 12), ipady=4)

        tk.Label(controls, text="Marker color filter (HSV hue 0–179)",
                 bg="#111827", fg="#d1d5db").grid(row=2, column=0, columnspan=8,
                                                  sticky="w", pady=(12, 2))
        self._scale(controls, "Hue", self.hue, 0, 179, 3)
        self._scale(controls, "Tolerance", self.hue_tolerance, 1, 40, 4)
        self._scale(controls, "Min saturation", self.min_saturation, 0, 255, 5)
        self._scale(controls, "Min brightness", self.min_value, 0, 255, 6)

        actions = tk.Frame(self.root, bg="#111827", padx=14)
        actions.pack(fill="x", pady=(2, 8))
        tk.Button(actions, text="Apply region", command=self._validate_region,
                  bg="#2563eb", fg="white", relief="flat", padx=14).pack(side="left")
        tk.Button(actions, text="Pause tracking", command=self._toggle,
                  bg="#374151", fg="white", relief="flat", padx=14).pack(side="left", padx=8)

        self.status = tk.Label(self.root, text="Initializing capture…", bg="#111827",
                               fg="#fbbf24", font=("Segoe UI", 11, "bold"))
        self.status.pack(anchor="w", padx=16, pady=(4, 2))
        self.direction = tk.Label(self.root, text="—", bg="#111827", fg="#34d399",
                                  font=("Segoe UI", 28, "bold"))
        self.direction.pack(anchor="w", padx=16)
        self.details = tk.Label(self.root, text="Waiting for a visible checkpoint marker",
                                bg="#111827", fg="#9ca3af", font=("Segoe UI", 10))
        self.details.pack(anchor="w", padx=16, pady=(0, 8))

        self.preview = tk.Label(self.root, bg="#030712", text="Screen preview",
                                fg="#6b7280", height=12)
        self.preview.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        footer = tk.Label(self.root,
            text="Tracks the bright checkpoint core • no game memory access • no input automation",
            bg="#0b1220", fg="#9ca3af", font=("Segoe UI", 8), pady=8)
        footer.pack(fill="x", side="bottom")

    def _scale(self, parent, label, variable, low, high, row):
        tk.Label(parent, text=label, bg="#111827", fg="#9ca3af").grid(
            row=row, column=0, sticky="w")
        scale = tk.Scale(parent, from_=low, to=high, orient="horizontal",
                          variable=variable, length=500, showvalue=True,
                          bg="#111827", fg="#e5e7eb", troughcolor="#374151",
                          highlightthickness=0, bd=0)
        scale.grid(row=row, column=1, columnspan=7, sticky="w")

    def _region(self):
        x, y, w, h = (int(v.get()) for v in
                      (self.roi_x, self.roi_y, self.roi_w, self.roi_h))
        if x < 0 or y < 0 or w < 80 or h < 80:
            raise ValueError("Region must be positive and at least 80×80 pixels.")
        return {"left": x, "top": y, "width": w, "height": h}

    def _validate_region(self):
        try:
            self._region()
            self.status.config(text="Region applied", fg="#34d399")
        except Exception as exc:
            messagebox.showerror("Invalid screen region", str(exc))

    def _toggle(self):
        self.running = not self.running
        self.status.config(text="Tracking active" if self.running else "Tracking paused",
                           fg="#34d399" if self.running else "#fbbf24")

    def _tick(self):
        if self.running:
            try:
                self._capture_and_detect()
            except Exception as exc:
                self.status.config(text=f"Capture error: {exc}", fg="#f87171")
        self.root.after(180, self._tick)

    def _capture_and_detect(self):
        region = self._region()
        frame = np.array(self.sct.grab(region))[:, :, :3]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        hue = self.hue.get()
        tol = self.hue_tolerance.get()
        low_h, high_h = hue - tol, hue + tol
        sat, val = self.min_saturation.get(), self.min_value.get()
        if low_h < 0 or high_h > 179:
            mask_a = cv2.inRange(hsv, np.array([max(0, low_h), sat, val]),
                                 np.array([min(179, high_h), 255, 255]))
            mask_b = np.zeros_like(mask_a)
            if low_h < 0:
                mask_b = cv2.inRange(hsv, np.array([180 + low_h, sat, val]),
                                     np.array([179, 255, 255]))
            else:
                mask_b = cv2.inRange(hsv, np.array([0, sat, val]),
                                     np.array([high_h - 180, 255, 255]))
            mask = cv2.bitwise_or(mask_a, mask_b)
        else:
            mask = cv2.inRange(hsv, np.array([low_h, sat, val]),
                               np.array([high_h, 255, 255]))

        # The checkpoint in the supplied reference image is a red translucent
        # gate with a small bright white core. First locate the red gate, then
        # search only inside/near it for the white glowing core.
        red_gate = cv2.medianBlur(mask, 5)
        red_gate = cv2.dilate(red_gate, np.ones((41, 41), np.uint8), iterations=1)

        white_core = cv2.inRange(
            hsv,
            np.array([0, 0, 190], dtype=np.uint8),
            np.array([179, 115, 255], dtype=np.uint8)
        )
        target_mask = cv2.bitwise_and(white_core, red_gate)
        target_mask = cv2.medianBlur(target_mask, 5)
        target_mask = cv2.morphologyEx(
            target_mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
        )
        contours, _ = cv2.findContours(target_mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        contours = [c for c in contours
                    if 8 <= cv2.contourArea(c) <= 3500]

        display = frame.copy()
        center_x, center_y = region["width"] // 2, region["height"] // 2
        cv2.drawMarker(display, (center_x, center_y), (255, 255, 255),
                       cv2.MARKER_CROSS, 18, 1)

        if contours:
            contour = max(contours, key=cv2.contourArea)
            moments = cv2.moments(contour)
            if moments["m00"]:
                px = int(moments["m10"] / moments["m00"])
                py = int(moments["m01"] / moments["m00"])
                cv2.circle(display, (px, py), 12, (0, 255, 0), 2)
                dx, dy = px - center_x, py - center_y
                horizontal = "RIGHT" if dx > 25 else "LEFT" if dx < -25 else "CENTER"
                vertical = "DOWN" if dy > 25 else "UP" if dy < -25 else "CENTER"
                self.direction.config(text=f"{horizontal}  /  {vertical}")
                self.details.config(text=f"Checkpoint core offset: X {dx:+d}px, Y {dy:+d}px")
                self.status.config(text="Checkpoint marker detected", fg="#34d399")
        else:
            self.direction.config(text="SEARCHING")
            self.details.config(text="No matching marker in selected region")
            self.status.config(text="Waiting for checkpoint marker", fg="#fbbf24")

        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        image.thumbnail((710, 300))
        self.preview_image = ImageTk.PhotoImage(image)
        self.preview.config(image=self.preview_image, text="")

    def _close(self):
        self.running = False
        try:
            self.sct.close()
        finally:
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SnowPilotApp(root)
    root.mainloop()
