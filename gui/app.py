"""Small Tk desktop interface for the separate portable native demonstrator.

The application itself uses only Python's standard library. Numerical work and
dependency installation run in the isolated environment managed by jobs.py.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .jobs import JobManager
from .rendering import mesh_cells, signed_color


ROOT = Path(__file__).resolve().parents[1]
CASES = {
    '70 mm · straight tapered baseline': ('S6_C1_baseline', 55.0),
    '105 mm · curved span-only candidate': ('Curve_Example_105_SpanOnly', 80.0),
}
MODES = {
    'Rigid wing · native UVLM': 'rigid',
    'Flexible wing · UVLM + SHARPy': 'coupled',
}
ACTIVE = {'checking', 'creating_environment', 'installing_dependencies', 'running', 'cancelling',
          'verifying_output', 'checking_output', 'pulling_sharpy_image', 'verifying_dependencies'}
TERMINAL = {'idle', 'completed', 'failed', 'cancelled'}
COLORS = {'bg': '#edf2f6', 'ink': '#163047', 'muted': '#556b7d', 'teal': '#006d77',
          'border': '#d7e2e9', 'canvas': '#f6fafc', 'warning': '#7b4c00'}


class RecordedView(ttk.Frame):
    """Replay only recorded geometry, wake quads and native panel fields."""

    def __init__(self, parent):
        super().__init__(parent)
        self.frames = []
        self.frame_index = tk.IntVar(value=0)
        self.show_wake = tk.BooleanVar(value=True)
        self.camera = tk.StringVar(value='ISO')
        self.playing = False
        self._play_after = None
        self.points = []
        self.limit = 1.0
        self.canvas = tk.Canvas(self, background=COLORS['canvas'], highlightthickness=0,
                                height=340, borderwidth=0)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Configure>', lambda _: self.draw())
        controls = ttk.Frame(self, padding=(10, 8))
        controls.pack(fill='x')
        self.play_button = ttk.Button(controls, text='Play recording', command=self.toggle, state='disabled')
        self.play_button.pack(side='left')
        self.slider = ttk.Scale(controls, from_=0, to=1, command=self._scrub, state='disabled')
        self.slider.pack(side='left', fill='x', expand=True, padx=12)
        ttk.Checkbutton(controls, text='Wake', variable=self.show_wake, command=self.draw).pack(side='left')
        camera = ttk.Combobox(controls, textvariable=self.camera, values=('ISO', 'TOP', 'SIDE'),
                             width=6, state='readonly')
        camera.pack(side='left', padx=(12, 0))
        camera.bind('<<ComboboxSelected>>', lambda _: self.draw())
        self.caption = ttk.Label(self, text='No recording loaded. Run a case to view native frames.',
                                 wraplength=720, padding=(10, 0, 10, 9), style='Muted.TLabel')
        self.caption.pack(fill='x')
        ttk.Label(self, text='Blue −  /  white 0  /  red + : signed normal load / area (Pa). '
                  'Native panel winding; this is not absolute pressure. Replay is slowed.',
                  wraplength=720, padding=(10, 0, 10, 10), style='Small.TLabel').pack(fill='x')

    def load(self, frames):
        if self._play_after is not None:
            self.after_cancel(self._play_after)
            self._play_after = None
        self.playing = False
        self.frames = frames
        self.play_button.configure(text='Play recording', state='normal' if frames else 'disabled')
        self.slider.configure(to=max(1, len(frames)-1), state='normal' if frames else 'disabled')
        self.points = []
        values = []
        for frame in frames:
            for mesh in frame.get('meshesWorldM', {}).values():
                self.points.extend(p for row in mesh for p in row)
            for wing in frame.get('wings', {}).values():
                self.points.extend(p for quad in wing.get('wake', {}).get('verticesWorldM', []) for p in quad)
                values.extend(abs(p['signedPteraNormalPressurePa']) for p in wing.get('panels', [])
                              if isinstance(p.get('signedPteraNormalPressurePa'), (int, float)))
        self.limit = max(values, default=1.0) or 1.0
        self.frame_index.set(max(0, len(frames)-1))
        self.slider.set(self.frame_index.get())
        self.draw()

    def destroy(self):
        if self._play_after is not None:
            self.after_cancel(self._play_after)
            self._play_after = None
        super().destroy()

    def _scrub(self, value):
        if self.frames:
            self.frame_index.set(min(len(self.frames)-1, max(0, round(float(value)))))
            self.draw()

    def toggle(self):
        self.playing = not self.playing
        self.play_button.configure(text='Pause' if self.playing else 'Play recording')
        if self.playing:
            if self.frame_index.get() >= len(self.frames)-1:
                self.frame_index.set(0)
            self.slider.set(self.frame_index.get())
            self.draw()
            self._play_after = self.after(100, self._advance)
        elif self._play_after is not None:
            self.after_cancel(self._play_after)
            self._play_after = None

    def _advance(self):
        self._play_after = None
        if not self.playing or not self.frames or not self.winfo_exists():
            return
        self.frame_index.set(min(len(self.frames)-1, self.frame_index.get()+1))
        self.slider.set(self.frame_index.get())
        self.draw()
        if self.frame_index.get() >= len(self.frames)-1:
            self.playing = False
            self.play_button.configure(text='Play recording')
            return
        self._play_after = self.after(100, self._advance)

    def _project(self, p):
        x, y, z = p
        if self.camera.get() == 'TOP':
            return y, -x
        if self.camera.get() == 'SIDE':
            return x, -z
        return .78*(y-x), .38*(x+y)-.92*z

    def draw(self):
        self.canvas.delete('all')
        width, height = max(100, self.canvas.winfo_width()), max(100, self.canvas.winfo_height())
        if not self.frames:
            self.canvas.create_text(width/2, height/2-15, text='Your native wing recording will appear here',
                                    fill=COLORS['muted'], font=('Segoe UI', 13))
            self.canvas.create_text(width/2, height/2+15, text='Prepare environment → choose parameters → run simulation',
                                    fill=COLORS['muted'], font=('Segoe UI', 10))
            return
        frame = self.frames[self.frame_index.get()]
        points = self.points or [[0, 0, 0]]
        projected = [self._project(p) for p in points]
        lo = [min(p[k] for p in projected) for k in range(2)]
        hi = [max(p[k] for p in projected) for k in range(2)]
        scale = min((width-90)/max(hi[0]-lo[0], .01), (height-90)/max(hi[1]-lo[1], .01))
        centre = [(lo[k]+hi[k])/2 for k in range(2)]

        def screen(p):
            u, v = self._project(p)
            return width/2+(u-centre[0])*scale, height/2+(v-centre[1])*scale

        for k in range(1, 7):
            x = width*k/7
            self.canvas.create_line(x, 0, x, height, fill='#e9f0f5')
        for k in range(1, 5):
            y = height*k/5
            self.canvas.create_line(0, y, width, y, fill='#e9f0f5')
        if self.show_wake.get():
            for side in ('left', 'right'):
                wake = frame.get('wings', {}).get(side, {}).get('wake', {})
                for quad in reversed(wake.get('verticesWorldM', [])):
                    coords = [v for p in quad for v in screen(p)]
                    self.canvas.create_polygon(coords, fill='#dce6f3', outline='#9bb6da', width=1)
        for side, corners, pressure in mesh_cells(frame):
            coords = [v for p in corners for v in screen(p)]
            fill = signed_color(pressure, self.limit) if pressure is not None else '#edf3f6'
            self.canvas.create_polygon(coords, fill=fill, outline='#45687d', width=1.2)
        for side, color in (('left', '#007d83'), ('right', '#7c5295')):
            mesh = frame.get('meshesWorldM', {}).get(side, [])
            if mesh:
                x, y = screen(mesh[0][0])
                self.canvas.create_oval(x-4, y-4, x+4, y+4, fill=color, outline='white')
                self.canvas.create_text(x+9, y-10, text=side.title(), fill=color, anchor='w',
                                        font=('Segoe UI', 10, 'bold'))
        cg = frame.get('cgWorldM', [0, 0, 0])
        start = screen(cg)
        for index, label, color in ((0, 'X', '#b8544b'), (1, 'Y', '#467b50'), (2, 'Z', '#4d79b5')):
            point = list(cg)
            point[index] += .025
            end = screen(point)
            self.canvas.create_line(*start, *end, fill=color, arrow='last', width=2)
            self.canvas.create_text(end[0]+8, end[1], text=label, fill=color, font=('Segoe UI', 9, 'bold'))
        self.canvas.create_text(14, 15, anchor='nw', text='RECORDED NATIVE GEOMETRY  ·  FIXED BODY',
                                fill=COLORS['muted'], font=('Segoe UI', 9, 'bold'))
        self.canvas.create_text(14, height-18, anchor='sw', text=f'Colour range: ±{self.limit:.3g} Pa · common to all frames',
                                fill=COLORS['muted'], font=('Segoe UI', 9))
        force = frame.get('forceWorldN', [0, 0, 0])
        self.caption.configure(text=f"Frame {self.frame_index.get()+1}/{len(self.frames)}  ·  "
            f"t = {frame.get('timestampS', 0):.6f} s  ·  phase {math.degrees(frame.get('unwrappedPhaseRad', 0)):.1f}°  ·  "
            f"pair Fx / Fy / Fz = {force[0]*1000:+.3f} / {force[1]*1000:+.3f} / {force[2]*1000:+.3f} mN")


class Application(ttk.Frame):
    def __init__(self, master, manager=None):
        super().__init__(master, padding=18)
        self.master = master
        self.manager = manager or JobManager(ROOT)
        self.pack(fill='both', expand=True)
        self.variables = {}
        self.controls = []
        self.last_log = None
        self.last_terminal = None
        self.loaded_job = None
        self.result = None
        self.plot_original = None
        self.plot_display = None
        self.close_when_idle = False
        self.opening = False
        self.opened_results = queue.SimpleQueue()
        self._poll_after = None
        self._style()
        self._build()
        self.master.protocol('WM_DELETE_WINDOW', self._close)
        self.manager.environment_status(refresh=True)
        self._poll_after = self.after(100, self._poll)

    def _style(self):
        style = ttk.Style()
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('.', font=('Segoe UI', 10), background=COLORS['bg'], foreground=COLORS['ink'])
        style.configure('TFrame', background=COLORS['bg'])
        style.configure('TLabel', background=COLORS['bg'])
        style.configure('Title.TLabel', font=('Segoe UI', 23, 'bold'))
        style.configure('Heading.TLabel', font=('Segoe UI', 12, 'bold'))
        style.configure('Muted.TLabel', foreground=COLORS['muted'])
        style.configure('Small.TLabel', foreground=COLORS['muted'], font=('Segoe UI', 9))
        style.configure('Status.TLabel', foreground=COLORS['teal'], font=('Segoe UI', 10, 'bold'))
        style.configure('TButton', padding=(11, 7))
        style.configure('Primary.TButton', background=COLORS['teal'], foreground='white', font=('Segoe UI', 10, 'bold'))
        style.map('Primary.TButton', background=[('active', '#00858c'), ('disabled', '#b8c7cd')],
                  foreground=[('disabled', '#48626c')])
        style.configure('TNotebook.Tab', padding=(14, 8))
        style.configure('TLabelframe', bordercolor=COLORS['border'])
        style.configure('TLabelframe.Label', font=('Segoe UI', 11, 'bold'))

    def _build(self):
        ttk.Label(self, text='Hummingbird Wing Lab', style='Title.TLabel').pack(anchor='w')
        ttk.Label(self, text='Adjust a wing. Run the native solver. Inspect the recorded loads and geometry.',
                  style='Muted.TLabel').pack(anchor='w', pady=(4, 14))
        body = ttk.Frame(self)
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 18))
        form_canvas = tk.Canvas(left, width=312, background=COLORS['bg'], highlightthickness=0)
        form_scroll = ttk.Scrollbar(left, orient='vertical', command=form_canvas.yview)
        form_scroll.pack(side='right', fill='y')
        form_canvas.pack(side='left', fill='both', expand=True)
        form_canvas.configure(yscrollcommand=form_scroll.set)
        form = ttk.Frame(form_canvas, padding=(0, 0, 8, 10))
        form_window = form_canvas.create_window(0, 0, window=form, anchor='nw')
        form.bind('<Configure>', lambda _: form_canvas.configure(scrollregion=form_canvas.bbox('all')))
        form_canvas.bind('<Configure>', lambda event: form_canvas.itemconfigure(form_window, width=event.width))
        prepare_heading = ttk.Frame(form)
        prepare_heading.pack(fill='x')
        ttk.Label(prepare_heading, text='1   Prepare once', style='Heading.TLabel').pack(side='left')
        self.recheck_button = ttk.Button(prepare_heading, text='Recheck', command=self._recheck)
        self.recheck_button.pack(side='right')
        self.environment_label = ttk.Label(form, text='Checking Python and dependencies…', wraplength=300,
                                            style='Small.TLabel')
        self.environment_label.pack(fill='x', pady=(5, 8))
        self.setup_button = ttk.Button(form, text='Prepare / repair environment', command=self._prepare_environment)
        self.setup_button.pack(fill='x')
        ttk.Label(form, text='Installs pinned packages into this download’s .venv. Internet is needed for first setup.',
                  style='Small.TLabel', wraplength=300).pack(fill='x', pady=(5, 14))
        ttk.Separator(form).pack(fill='x', pady=(0, 12))
        ttk.Label(form, text='2   Choose wing and motion', style='Heading.TLabel').pack(anchor='w')
        self._choice(form, 'wing_case', 'Wing geometry', list(CASES), list(CASES)[0], self._case_changed)
        self._choice(form, 'mode', 'Solver', list(MODES), list(MODES)[0], self._mode_changed)
        self.image_button = ttk.Button(form, text='Prepare SHARPy image', command=self._prepare_image)
        self.image_button.pack(fill='x', pady=(6, 0))
        grid = ttk.Frame(form)
        grid.pack(fill='x', pady=(4, 3))
        grid.columnconfigure(1, weight=1)
        fields = [('frequency_hz', 'Frequency  ·  Hz', '25'),
                  ('flap_amplitude_deg', 'Stroke amplitude  ·  °', '55'),
                  ('twist_amplitude_deg', 'Twist amplitude  ·  °', '24'),
                  ('camber_scale', 'Membrane camber scale', '0.35'),
                  ('stiffness_scale', 'Beam stiffness scale', '4.285714285714286'),
                  ('steps', 'Recorded native frames', '12')]
        for row, (name, label, default) in enumerate(fields):
            ttk.Label(grid, text=label).grid(row=row, column=0, sticky='w', pady=5)
            var = tk.StringVar(value=default)
            self.variables[name] = var
            if name == 'steps':
                widget = ttk.Spinbox(grid, from_=2, to=96, increment=1, textvariable=var, width=9)
            else:
                widget = ttk.Entry(grid, textvariable=var, width=12)
            widget.grid(row=row, column=1, sticky='ew', padx=(9, 0), pady=4)
            self.controls.append((widget, 'normal'))
            if name == 'stiffness_scale':
                self.stiffness_entry = widget
        ttk.Label(form, text='dt = 1 ms · 4 × 2 panels per wing · maximum 96 frames. '
                  'Stiffness affects flexible mode only.', style='Small.TLabel', wraplength=300).pack(fill='x', pady=(4, 13))
        ttk.Separator(form).pack(fill='x', pady=(0, 12))
        ttk.Label(form, text='3   Run and inspect', style='Heading.TLabel').pack(anchor='w')
        buttons = ttk.Frame(form)
        buttons.pack(fill='x', pady=(8, 0))
        self.run_button = ttk.Button(buttons, text='Run simulation', command=self._run, style='Primary.TButton')
        self.run_button.pack(side='left', fill='x', expand=True)
        self.cancel_button = ttk.Button(buttons, text='Cancel', command=self._cancel, state='disabled')
        self.cancel_button.pack(side='left', padx=(6, 0))
        self.status_label = ttk.Label(form, text='Ready to prepare the environment.', wraplength=300,
                                       style='Status.TLabel')
        self.status_label.pack(fill='x', pady=(10, 5))
        self.progress = ttk.Progressbar(form, maximum=1.0, mode='determinate')
        self.progress.pack(fill='x')
        ttk.Label(form, text='A short, cold-start fixed-rig example. It does not establish hover, physical validation '
                  'or numerical convergence, and does not reproduce the complete paper study.',
                  wraplength=300, style='Small.TLabel').pack(fill='x', pady=(12, 0))
        results = ttk.Frame(body)
        results.grid(row=0, column=1, sticky='nsew')
        self.result_title = ttk.Label(results, text='No result yet', style='Heading.TLabel')
        self.result_title.pack(anchor='w')
        self.result_info = ttk.Label(results, text='Each run creates a separate folder. Changing the form leaves saved results intact.',
                                      wraplength=780, style='Small.TLabel')
        self.result_info.pack(fill='x', pady=(4, 10))
        self.tabs = ttk.Notebook(results)
        self.tabs.pack(fill='both', expand=True)
        self.viewer = RecordedView(self.tabs)
        self.tabs.add(self.viewer, text='Wing & wake')
        self.plot_frame = ttk.Frame(self.tabs)
        self.tabs.add(self.plot_frame, text='Load history')
        self.plot_label = ttk.Label(self.plot_frame, text='The native signed-load history appears after a run.',
                                     anchor='center', style='Muted.TLabel')
        self.plot_label.pack(fill='both', expand=True, padx=8, pady=8)
        self.plot_frame.bind('<Configure>', lambda _: self._fit_plot())
        self.details = self._text_tab('Result details')
        self.log = self._text_tab('Run log')
        footer = ttk.Frame(results)
        footer.pack(fill='x', pady=(9, 0))
        self.open_button = ttk.Button(footer, text='Open result folder', command=self._open_result, state='disabled')
        self.open_button.pack(side='left')
        self.saved_button = ttk.Button(footer, text='Reopen saved result…', command=self._reopen_result)
        self.saved_button.pack(side='left', padx=(7, 0))
        ttk.Button(footer, text='Parameter guide', command=self._parameter_guide).pack(side='right')
        self._mode_changed()
        self._bind_form_scroll(form, form_canvas)

    def _bind_form_scroll(self, parent, canvas):
        def wheel(event):
            if getattr(event, 'num', None) == 4:
                amount = -1
            elif getattr(event, 'num', None) == 5:
                amount = 1
            else:
                amount = -int(event.delta/120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
            canvas.yview_scroll(amount, 'units')
            return 'break'
        for widget in (parent, *parent.winfo_children()):
            widget.bind('<MouseWheel>', wheel)
            widget.bind('<Button-4>', wheel)
            widget.bind('<Button-5>', wheel)
            if widget is not parent and widget.winfo_children():
                self._bind_form_scroll(widget, canvas)

    def _text_tab(self, title):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        text = tk.Text(frame, wrap='word', borderwidth=0, background='#f8fafc', foreground=COLORS['ink'],
                       font=('Consolas', 10), padx=14, pady=12, state='disabled')
        scrollbar = ttk.Scrollbar(frame, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        text.pack(fill='both', expand=True)
        return text

    def _choice(self, parent, name, label, values, default, callback):
        ttk.Label(parent, text=label).pack(anchor='w', pady=(8, 3))
        var = tk.StringVar(value=default)
        self.variables[name] = var
        combo = ttk.Combobox(parent, textvariable=var, values=values, state='readonly', width=32)
        combo.pack(fill='x')
        combo.bind('<<ComboboxSelected>>', lambda _: callback())
        self.controls.append((combo, 'readonly'))

    def _case_changed(self):
        _, stroke = CASES[self.variables['wing_case'].get()]
        self.variables['frequency_hz'].set('25')
        self.variables['flap_amplitude_deg'].set(str(stroke))
        self.variables['twist_amplitude_deg'].set('24')

    def _mode_changed(self):
        if hasattr(self, 'stiffness_entry'):
            self.stiffness_entry.configure(state='normal' if MODES[self.variables['mode'].get()] == 'coupled' else 'disabled')

    def _prepare_image(self):
        try:
            self.manager.prepare_sharpy_image()
            self.tabs.select(self.log.master)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror('Cannot prepare SHARPy image', str(exc), parent=self.master)

    def _params(self):
        params = {'wing_case': CASES[self.variables['wing_case'].get()][0],
                  'mode': MODES[self.variables['mode'].get()], 'wall_budget_s': 300.0}
        for name in ('frequency_hz', 'flap_amplitude_deg', 'twist_amplitude_deg', 'camber_scale', 'stiffness_scale'):
            params[name] = float(self.variables[name].get())
        params['steps'] = int(self.variables['steps'].get())
        return params

    def _prepare_environment(self):
        try:
            self.manager.install_environment()
            self.tabs.select(self.log.master)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror('Cannot prepare environment', str(exc), parent=self.master)

    def _recheck(self):
        self.manager.environment_status(refresh=True)

    def _run(self):
        try:
            self.manager.start(self._params())
            self.viewer.playing = False
            self.status_label.configure(text='Checking this run’s environment…')
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror('Check run settings', str(exc), parent=self.master)

    def _cancel(self):
        self.manager.cancel()
        self.status_label.configure(text='Cancellation requested; waiting for safe cleanup…')

    @staticmethod
    def _set_text(widget, value):
        widget.configure(state='normal')
        widget.delete('1.0', 'end')
        widget.insert('1.0', value)
        widget.configure(state='disabled')

    def _poll(self):
        self._poll_after = None
        try:
            while True:
                result, error = self.opened_results.get_nowait()
                self.opening = False
                if error:
                    messagebox.showerror('Could not reopen result', error, parent=self.master)
                else:
                    self._display_result(result)
        except queue.Empty:
            pass
        status = self.manager.status()
        stage = status.get('stage', 'idle')
        busy = stage not in TERMINAL or self.opening
        env = self.manager.environment_status()
        if env.get('checking'):
            environment_text = 'Checking the isolated environment…'
        elif env.get('ready_rigid'):
            if env.get('ready_coupled'):
                environment_text = 'Native packages ready. Docker + SHARPy image ready.'
            else:
                environment_text = 'Rigid mode ready. Flexible mode needs Docker + the pinned SHARPy image.'
        else:
            environment_text = env.get('message') or 'Prepare the environment before running a case.'
        if len(environment_text) > 230:
            environment_text = environment_text[:227]+'…'
        self.environment_label.configure(text=environment_text)
        for widget, normal in self.controls:
            widget.configure(state='disabled' if busy else normal)
        if not busy:
            self._mode_changed()
        self.setup_button.configure(state='disabled' if busy else 'normal')
        self.recheck_button.configure(state='disabled' if busy else 'normal')
        self.image_button.configure(state='disabled' if busy or not env.get('docker', {}).get('available') else 'normal')
        mode = MODES[self.variables['mode'].get()]
        ready = env.get('ready_coupled' if mode == 'coupled' else 'ready_rigid', False)
        self.run_button.configure(state='normal' if not busy and ready else 'disabled')
        self.cancel_button.configure(state='normal' if busy and stage != 'cancelling' else 'disabled')
        self.saved_button.configure(state='disabled' if busy else 'normal')
        self.progress['value'] = status.get('progress_fraction') or 0
        if self.opening:
            self.cancel_button.configure(state='disabled')
            self.status_label.configure(text='Opening and checking the saved native recording…')
        elif busy:
            elapsed = status.get('elapsed_s', 0)
            if status.get('kind') == 'simulation':
                message = f"{stage.replace('_', ' ').title()} · {status.get('frames_completed', 0)} / " \
                    f"{status.get('frames_requested', 0)} native frames · {elapsed:.0f} s elapsed"
            else:
                message = f"{stage.replace('_', ' ').title()} · {elapsed:.0f} s elapsed"
            self.status_label.configure(text=message)
        elif stage != 'idle':
            self.status_label.configure(text=(status.get('error') or stage.title()))
        elif ready:
            self.status_label.configure(text='Ready. Choose settings and run simulation.')
        else:
            self.status_label.configure(text='Prepare environment to enable Run simulation.')
        log_text = status.get('log_tail') or 'Solver and setup messages will appear here.'
        if log_text != self.last_log:
            self._set_text(self.log, log_text)
            self.log.see('end')
            self.last_log = log_text
        identity = status.get('id')
        if not busy and identity and identity != self.last_terminal:
            self.last_terminal = identity
            if status.get('kind') in ('setup', 'sharpy_image'):
                self.manager.environment_status(refresh=True)
            elif status.get('result_available'):
                self._load_result(identity)
            elif stage == 'failed':
                self.tabs.select(self.log.master)
        if self.close_when_idle and not busy:
            self.master.destroy()
            return
        self._poll_after = self.after(350, self._poll)

    def destroy(self):
        if self._poll_after is not None:
            self.after_cancel(self._poll_after)
            self._poll_after = None
        super().destroy()

    def _load_result(self, identity):
        try:
            result = self.manager.completed_results(identity)
            self._display_result(result)
        except Exception as exc:
            self.status_label.configure(text=f'Could not load result: {exc}')

    def _display_result(self, result):
        """Display an actual bounded result dictionary, including saved recordings."""
        try:
            self.result = result
            identity = result.get('job', {}).get('id') or Path(result['output_dir']).name
            self.loaded_job = identity
            summary = result.get('summary') or {}
            config = result.get('configuration') or {}
            frames = result.get('frames') or []
            job = result.get('job') or {}
            state = job.get('stage') or summary.get('status', 'unknown')
            mode = config.get('mode', result.get('parameters', {}).get('mode', '?'))
            self.result_title.configure(text=f"{str(state).title()} · {mode} native recording · {len(frames)} frames")
            self.result_info.configure(text=f"Saved run {identity}  |  "
                f"{config.get('frequencyHz', '?')} Hz · stroke {config.get('flapAmplitudeDeg', '?')}° · "
                f"twist {config.get('twistAmplitudeDeg', '?')}° · "
                f"recorded {summary.get('completedDurationS', 0):.6f} s. Settings shown belong to this saved run.")
            self.viewer.load(frames)
            self.plot_original = None
            plot = result.get('plot_path')
            if plot and Path(plot).is_file():
                try:
                    self.plot_original = tk.PhotoImage(file=str(plot))
                    self._fit_plot()
                except tk.TclError:
                    self.plot_label.configure(image='', text='Plot preview unavailable. Open the result folder to view loads.png.')
            else:
                self.plot_label.configure(image='', text='No load-history plot was produced for this run.')
            self._set_text(self.details, self._details_text(result))
            self.open_button.configure(state='normal')
            self.tabs.select(self.viewer)
        except Exception as exc:
            self.status_label.configure(text=f'Could not load result: {exc}')

    @staticmethod
    def _details_text(result):
        summary = result.get('summary') or {}
        config = result.get('configuration') or {}
        frames = result.get('frames') or []
        text = ['SAVED NATIVE RESULT', '', f"Status: {summary.get('status', 'unknown')}",
                f"Folder: {result.get('output_dir', '')}",
                f"Completed frames: {summary.get('completedNativeFrames', len(frames))}",
                f"Recorded physical time: {summary.get('completedDurationS', 0):.6f} s",
                f"Wall time: {summary.get('elapsedWallS', 0):.2f} s", '', 'EFFECTIVE SETTINGS']
        for key in ('case', 'semiSpanM', 'frequencyHz', 'flapAmplitudeDeg', 'twistAmplitudeDeg', 'membraneCamberScale',
                    'effectiveBeamStiffnessScale', 'spanPanels', 'chordPanels', 'nativeDtS', 'structuralDtS',
                    'structuralFeedbackEnabled', 'sharpyImage'):
            if key in config:
                text.append(f'{key}: {config[key]}')
        if frames:
            last = frames[-1]
            text += ['', 'LAST RECORDED FRAME · SIGNED VALUES']
            for label, vector, multiplier, unit in (
                    ('Pair force XYZ', last.get('forceWorldN'), 1000, 'mN'),
                    ('Pair moment XYZ', last.get('momentAboutCgWorldNm'), 1000, 'mN·m'),
                    ('Left force XYZ', last.get('wings', {}).get('left', {}).get('forceWorldN'), 1000, 'mN'),
                    ('Right force XYZ', last.get('wings', {}).get('right', {}).get('forceWorldN'), 1000, 'mN')):
                if vector is not None:
                    text.append(f"{label}: " + ' / '.join(f'{v*multiplier:+.6g}' for v in vector) + f' {unit}')
            diag = last.get('numericalDiagnostics', {})
            text.append(f"Relative linear residual: {diag.get('relativeLinearResidual', 'unavailable')}")
            text.append(f"Maximum beam-Z change: {last.get('maximumElasticBeamZM', 0)*1000:.6g} mm")
        text += ['', f"Paired structural substeps: {summary.get('completedPairedStructuralSubsteps', 0)}",
                 f"Owned structural worker exit: {summary.get('structuralWorkerExitCode')}"]
        if result.get('independent_validation') is not None:
            text += ['', 'INDEPENDENT OUTPUT CHECK', str(result['independent_validation'])]
        if summary.get('failure'):
            text += ['', 'FAILURE / PARTIAL RESULT', str(summary['failure'])]
        if result.get('job', {}).get('error'):
            text += ['', 'DESKTOP JOB / OUTPUT CHECK FAILURE', str(result['job']['error'])]
        if result.get('errors'):
            text += ['', 'RESULT LOADING NOTES', *map(str, result['errors'])]
        text += ['', 'INTERPRETATION',
                 'The two wings are solved independently by the archived patched Ptera UVLM.',
                 'Flexible mode advances two real SHARPy beams and feeds their successor geometry back.',
                 'The body is fixed. Ambient velocity is zero; wake markers use prescribed transport.',
                 'The displayed panel field is signed normal force / area in Pa, not absolute pressure.',
                 'This short cold-start recording is not a converged mean-lift, hover or physical-validation result.',
                 'The complete paper reference and its resolution studies remain separate.']
        return '\n'.join(text)

    def _fit_plot(self):
        if self.plot_original is None:
            return
        width = max(200, self.plot_frame.winfo_width()-24)
        height = max(150, self.plot_frame.winfo_height()-24)
        factor = max(1, math.ceil(self.plot_original.width()/width), math.ceil(self.plot_original.height()/height))
        self.plot_display = self.plot_original.subsample(factor, factor)
        self.plot_label.configure(image=self.plot_display, text='')

    def _open_result(self):
        if not self.result:
            return
        path = str(self.result['output_dir'])
        try:
            if os.name == 'nt':
                os.startfile(path)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', path])
            else:
                subprocess.Popen(['xdg-open', path])
        except OSError as exc:
            messagebox.showerror('Could not open folder', f'{exc}\n\n{path}', parent=self.master)

    def _reopen_result(self):
        path = filedialog.askdirectory(title='Choose a native result folder containing summary.json',
                                      initialdir=ROOT/'outputs', parent=self.master)
        if not path:
            return
        self.opening = True

        def load():
            try:
                self.opened_results.put((self.manager.load_result(path), None))
            except Exception as exc:
                self.opened_results.put((None, str(exc)))

        threading.Thread(target=load, daemon=True).start()

    def _parameter_guide(self):
        messagebox.showinfo('Wing and solver parameters',
            'Wing geometry: selects a complete archived 70 mm or 105 mm wing. Selecting a wing resets '
            'its frequency, stroke and twist to fixture defaults.\n\n'
            'Frequency: 1–40 Hz. Stroke amplitude: 1–85°. Twist amplitude: 0–85°. '
            'These are motion amplitudes, not total peak-to-peak angles.\n\n'
            'Reference camber scale: 0.01–1, default 0.35. Scales the reference membrane bulge.\n\n'
            'Beam stiffness scale: 0.1–20, default 4.2857. A numerical structural-model multiplier; '
            'used only with live SHARPy in flexible mode.\n\n'
            'Recorded frames: 2–96 including the initial state. Native dt is 0.001 s: '
            '12 frames cover 0.011 s. These short recordings are not converged mean-lift tests.\n\n'
            'Flexible mode requires Docker Desktop and the pinned public SHARPy image. '
            'Each case has a 300 s wall-time budget; a partial failed run is labelled as such.', parent=self.master)

    def _close(self):
        status = self.manager.status()
        if status.get('stage', 'idle') not in TERMINAL:
            if messagebox.askyesno('Cancel and close?', 'A job is still running. Request cancellation and close after safe cleanup?',
                                   parent=self.master):
                self.manager.cancel()
                self.close_when_idle = True
                self.status_label.configure(text='Waiting for the owned job to finish cleanup before closing…')
            return
        self.master.destroy()


def main():
    root = tk.Tk()
    root.title('Hummingbird Wing Lab · RIE Aeroelastic Sources')
    root.geometry('1220x850')
    root.minsize(1060, 780)
    root.configure(background=COLORS['bg'])
    Application(root)
    root.mainloop()


if __name__ == '__main__':
    main()
