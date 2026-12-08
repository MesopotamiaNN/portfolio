import sys
import random
import math
from PyQt6.QtCore import Qt, QTimer, QPointF, pyqtSignal, QThread, QTime, QSettings
from PyQt6.QtGui import QFont, QColor, QPainter, QBrush
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QPushButton, QFrame, QGridLayout, QMessageBox, 
    QStackedWidget, QDialog, QLineEdit, QComboBox, 
    QTimeEdit, QScrollArea, QSpinBox, QSizePolicy
)
from supabase import create_client

# ═══════════════════════════════════════════════════════════
# إعدادات Supabase والألوان
# ═══════════════════════════════════════════════════════════
SUPABASE_URL = "https://ewivzdrrujuwhkuqqgei.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV3aXZ6ZHJydWp1d2hrdXFxZ2VpIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODk1OTMwNDQsImV4cCI6MjEwNTE2OTA0NH0.ng8N-08Pl2SOr42Dw01fLSG6n8C17BNTG5XDVPdisM8"
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

COLORS = {
    "bg": "#0b1120", "card": "rgba(30, 41, 59, 0.6)", "card_hover": "rgba(45, 55, 72, 0.9)",
    "border": "rgba(255, 255, 255, 0.1)", "primary": "#3b82f6", 
    "success": "#10b981", "warning": "#f59e0b", "danger": "#ef4444",
    "text": "#f8fafc", "text_muted": "#94a3b8"
}

def F(size, bold=True):
    f = QFont("Segoe UI", size)
    f.setBold(bold)
    return f

# ═══════════════════════════════════════════════════════════
# 1. الخلفية
# ═══════════════════════════════════════════════════════════
class ParticleBackground(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.particles = [{
            'x': random.randint(0,1920), 'y': random.randint(0,1080),
            'size': random.randint(2,4), 'speed': random.uniform(0.1,0.2),
            'opacity': random.uniform(0.01,0.03), 'angle': random.uniform(0,6.28),
            'color': random.choice(['#38bdf8','#818cf8'])
        } for _ in range(10)]
        t = QTimer(self); t.timeout.connect(self.update_particles); t.start(100)

    def update_particles(self):
        for p in self.particles:
            p['x'] += math.cos(p['angle']) * p['speed']
            p['y'] += math.sin(p['angle']) * p['speed']
            if p['x'] < -50: p['x'] = self.width()+50
            if p['x'] > self.width()+50: p['x'] = -50
            if p['y'] < -50: p['y'] = self.height()+50
            if p['y'] > self.height()+50: p['y'] = -50
        self.update()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for pt in self.particles:
            c = QColor(pt['color']); c.setAlphaF(pt['opacity'])
            p.setBrush(QBrush(c)); p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(pt['x'],pt['y']), pt['size'], pt['size'])
        p.end()

# ═══════════════════════════════════════════════════════════
# 2. خيوط الجدول (تمت إعادة هيكلتها)
# ═══════════════════════════════════════════════════════════
class FetchLecturesThread(QThread):
    data_ready = pyqtSignal(list)
    def __init__(self, dept, stage):
        super().__init__()
        self.dept = dept
        self.stage = stage
    def run(self):
        try:
            res = supabase.table('lectures').select('*').eq('dept', self.dept).eq('stage', self.stage).execute()
            self.data_ready.emit(res.data or [])
        except Exception:
            self.data_ready.emit([])

class SaveLectureThread(QThread):
    save_completed = pyqtSignal(bool, str)
    def __init__(self, data, is_edit=False):
        super().__init__()
        self.data = dict(data)
        self.is_edit = is_edit
    def run(self):
        try:
            if self.is_edit:
                lec_id = self.data.pop('id')
                supabase.table('lectures').update(self.data).eq('id', lec_id).execute()
            else:
                supabase.table('lectures').insert(self.data).execute()
            self.save_completed.emit(True, "تم الحفظ")
        except Exception as e:
            self.save_completed.emit(False, str(e))

class DeleteLectureThread(QThread):
    delete_completed = pyqtSignal(bool)
    def __init__(self, lec_id):
        super().__init__()
        self.lec_id = lec_id
    def run(self):
        try:
            supabase.table('lectures').delete().eq('id', self.lec_id).execute()
            self.delete_completed.emit(True)
        except Exception:
            self.delete_completed.emit(False)

# ═══════════════════════════════════════════════════════════
# 3. نافذة إضافة/تعديل محاضرة
# ═══════════════════════════════════════════════════════════
class LectureDialog(QDialog):
    def __init__(self, dept, stage, data=None, parent=None):
        super().__init__(parent)
        self.dept = dept; self.stage = stage; self.data = data or {}
        self.is_edit = bool(data)
        self.setWindowTitle("تعديل" if self.is_edit else "إضافة محاضرة")
        self.setFixedSize(420, 550)
        self.setStyleSheet(f"background: {COLORS['bg']}; color: white;")
        
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        self.inputs = {}
        for key, lbl in [("subject", "اسم المادة"), ("hall_id", "القاعة"), ("professor_rfid", "اسم الأستاذ / رقم البطاقة")]:
            layout.addWidget(QLabel(lbl))
            inp = QLineEdit(str(self.data.get(key, '')))
            inp.setStyleSheet("background: rgba(0,0,0,0.3); padding: 10px; border-radius: 8px; color: white; border: 1px solid #333;")
            self.inputs[key] = inp
            layout.addWidget(inp)

        layout.addWidget(QLabel("اليوم"))
        self.day_combo = QComboBox()
        self.day_combo.addItems(["السبت", "الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس"])
        self.day_combo.setCurrentText(self.data.get('day', 'السبت'))
        self.day_combo.setStyleSheet("background: rgba(0,0,0,0.3); padding: 10px; border-radius: 8px; color: white;")
        layout.addWidget(self.day_combo)

        # --- حقول الوقت مع أزرار (+ و -) ---
        layout.addWidget(QLabel("الوقت (يزيد/ينقص 15 دقيقة)"))
        
        # وقت البداية
        start_layout = QHBoxLayout()
        btn_start_minus = QPushButton("-"); btn_start_minus.setFixedSize(30, 30); btn_start_minus.setStyleSheet("background: #ef4444; color: white; border-radius: 5px; font-weight: bold;")
        self.start_time = QTimeEdit(); self.start_time.setDisplayFormat("HH:mm")
        if self.data.get('start_time'): 
            t = QTime.fromString(self.data['start_time'][:5], "HH:mm")
            if t.isValid(): self.start_time.setTime(t)
        self.start_time.setStyleSheet("background: rgba(0,0,0,0.3); padding: 5px; border-radius: 8px; color: white; font-size: 16px; font-weight: bold;")
        self.start_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_start_plus = QPushButton("+"); btn_start_plus.setFixedSize(30, 30); btn_start_plus.setStyleSheet("background: #10b981; color: white; border-radius: 5px; font-weight: bold;")
        
        btn_start_minus.clicked.connect(lambda: self.adjust_time(self.start_time, -15))
        btn_start_plus.clicked.connect(lambda: self.adjust_time(self.start_time, 15))
        
        start_layout.addWidget(btn_start_minus); start_layout.addWidget(self.start_time); start_layout.addWidget(btn_start_plus)
        layout.addLayout(start_layout)

        layout.addWidget(QLabel("إلى"))

        # وقت النهاية
        end_layout = QHBoxLayout()
        btn_end_minus = QPushButton("-"); btn_end_minus.setFixedSize(30, 30); btn_end_minus.setStyleSheet("background: #ef4444; color: white; border-radius: 5px; font-weight: bold;")
        self.end_time = QTimeEdit(); self.end_time.setDisplayFormat("HH:mm")
        if self.data.get('end_time'): 
            t = QTime.fromString(self.data['end_time'][:5], "HH:mm")
            if t.isValid(): self.end_time.setTime(t)
        self.end_time.setStyleSheet("background: rgba(0,0,0,0.3); padding: 5px; border-radius: 8px; color: white; font-size: 16px; font-weight: bold;")
        self.end_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_end_plus = QPushButton("+"); btn_end_plus.setFixedSize(30, 30); btn_end_plus.setStyleSheet("background: #10b981; color: white; border-radius: 5px; font-weight: bold;")
        
        btn_end_minus.clicked.connect(lambda: self.adjust_time(self.end_time, -15))
        btn_end_plus.clicked.connect(lambda: self.adjust_time(self.end_time, 15))
        
        end_layout.addWidget(btn_end_minus); end_layout.addWidget(self.end_time); end_layout.addWidget(btn_end_plus)
        layout.addLayout(end_layout)

        layout.addStretch()

        # زر الحفظ (يغلق النافذة فقط ويعيد البيانات)
        self.save_btn = QPushButton("حفظ المحاضرة")
        self.save_btn.setStyleSheet(f"background: {COLORS['primary']}; color: white; padding: 12px; border-radius: 8px; font-weight: bold; font-size: 16px;")
        self.save_btn.clicked.connect(self.save)
        layout.addWidget(self.save_btn)

    def adjust_time(self, time_edit, minutes):
        new_time = time_edit.time().addSecs(minutes * 60)
        time_edit.setTime(new_time)

    def save(self):
        # التحقق من البيانات
        if not self.inputs["subject"].text().strip() or not self.inputs["hall_id"].text().strip(): 
            QMessageBox.warning(self, "تنبيه", "املأ الحقول الأساسية (اسم المادة والقاعة)")
            return
        
        # تجهيز البيانات وحفظها في متغير
        self.data_to_save = {
            "dept": self.dept, "stage": self.stage,
            "subject": self.inputs["subject"].text().strip(),
            "hall_id": self.inputs["hall_id"].text().strip(),
            "professor_rfid": self.inputs["professor_rfid"].text().strip(),
            "day": self.day_combo.currentText(),
            "start_time": self.start_time.time().toString("HH:mm:ss"),
            "end_time": self.end_time.time().toString("HH:mm:ss")
        }
        if self.is_edit: self.data_to_save["id"] = self.data["id"]
        
        # إغلاق النافذة بنجاح (بدون تنفيذ حفظ هنا)
        self.accept()

# ═══════════════════════════════════════════════════════════
# 4. بطاقة المحاضرة
# ═══════════════════════════════════════════════════════════
class LectureCard(QFrame):
    edit_signal = pyqtSignal(dict)
    delete_signal = pyqtSignal(int)

    def __init__(self, lec, parent=None):
        super().__init__(parent)
        self.lec = lec
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(135)
        
        self.setStyleSheet(f"""
            QFrame {{ 
                background: {COLORS['card']}; 
                border-radius: 8px; 
                border-right: 3px solid {COLORS['primary']};
                border-top: 1px solid {COLORS['border']};
                border-bottom: 1px solid {COLORS['border']};
                border-left: 1px solid {COLORS['border']};
            }}
            QFrame:hover {{ background: {COLORS['card_hover']}; }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(2)
        
        subj = QLabel(lec['subject'])
        subj.setFont(F(12)); subj.setStyleSheet("color: white; background: transparent; border: none;")
        
        time_lbl = QLabel(f"🕐 {lec['start_time'][:5]} - {lec['end_time'][:5]}")
        time_lbl.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; background: transparent; border: none;")
        
        hall = QLabel(f"📍 {lec['hall_id']}")
        hall.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; background: transparent; border: none;")
        
        prof = QLabel(f"👨‍🏫 {lec.get('professor_rfid', 'غير محدد')}")
        prof.setStyleSheet(f"color: #818cf8; font-size: 11px; background: transparent; border: none;")

        btn_layout = QHBoxLayout(); btn_layout.setContentsMargins(0, 2, 0, 0)
        
        edit_btn = QPushButton("✏️"); edit_btn.setFixedSize(26, 26); edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.setStyleSheet("background: rgba(59,130,246,0.2); border: none; border-radius: 5px;")
        edit_btn.clicked.connect(lambda: self.edit_signal.emit(self.lec))
        
        del_btn = QPushButton("🗑️"); del_btn.setFixedSize(26, 26); del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.setStyleSheet("background: rgba(239,68,68,0.2); border: none; border-radius: 5px;")
        del_btn.clicked.connect(lambda: self.delete_signal.emit(self.lec['id']))

        btn_layout.addWidget(edit_btn); btn_layout.addWidget(del_btn); btn_layout.addStretch()

        layout.addWidget(subj); layout.addWidget(time_lbl); layout.addWidget(hall); layout.addWidget(prof); layout.addLayout(btn_layout)

# ═══════════════════════════════════════════════════════════
# 5. صفحة الإعدادات
# ═══════════════════════════════════════════════════════════
class SettingsPage(QWidget):
    settings_changed = pyqtSignal()
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(100, 50, 100, 50)
        
        title = QLabel("إعدادات البرنامج"); title.setFont(F(28)); title.setStyleSheet("color: white; margin-bottom: 30px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(title)

        layout.addWidget(QLabel("اسم القسم:"))
        self.dept_input = QLineEdit(self.settings.value("dept_name", "القسم العلمي"))
        self.dept_input.setStyleSheet("background: rgba(0,0,0,0.3); padding: 15px; border-radius: 10px; color: white; font-size: 16px;")
        layout.addWidget(self.dept_input)

        layout.addWidget(QLabel("عدد المراحل الدراسية:"))
        self.stages_spin = QSpinBox(); self.stages_spin.setRange(1, 6)
        self.stages_spin.setValue(int(self.settings.value("stages_count", 4)))
        self.stages_spin.setStyleSheet("background: rgba(0,0,0,0.3); padding: 15px; border-radius: 10px; color: white; font-size: 16px;")
        layout.addWidget(self.stages_spin); layout.addSpacing(30)

        save_btn = QPushButton("حفظ الإعدادات"); save_btn.setStyleSheet(f"background: {COLORS['success']}; color: white; padding: 15px; border-radius: 10px; font-weight: bold; font-size: 16px;")
        save_btn.clicked.connect(self.save_settings); layout.addWidget(save_btn)
        layout.addStretch()

    def save_settings(self):
        self.settings.setValue("dept_name", self.dept_input.text().strip())
        self.settings.setValue("stages_count", self.stages_spin.value())
        self.settings_changed.emit()
        QMessageBox.information(self, "تم", "تم حفظ الإعدادات بنجاح")

# ═══════════════════════════════════════════════════════════
# 6. صفحة الجدول (الآن هي من تدير الحفظ)
# ═══════════════════════════════════════════════════════════
class SchedulePage(QWidget):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.current_stage = None
        self.stage_buttons = []
        self.active_threads = [] # لحماية الخيوط من الانهيار
        
        self.setStyleSheet("background: transparent;")
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        
        top_bar = QHBoxLayout()
        dept_name = self.settings.value("dept_name", "القسم العلمي")
        self.title_label = QLabel(f"جدول {dept_name}")
        self.title_label.setFont(F(24)); self.title_label.setStyleSheet("color: white;")
        
        # زر الإضافة أصبح ضخماً وواضحاً جداً
        btn_add = QPushButton("➕ إضافة محاضرة جديدة")
        btn_add.setFixedHeight(50)
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(f"""
            QPushButton {{
                background: #10b981; 
                color: white; 
                padding: 10px 30px; 
                border-radius: 8px; 
                font-weight: bold; 
                font-size: 16px;
                border: 2px solid #34d399;
            }}
            QPushButton:hover {{ background: #059669; }}
        """)
        btn_add.clicked.connect(self.add_lecture)
        
        top_bar.addWidget(self.title_label); top_bar.addStretch(); top_bar.addWidget(btn_add)
        self.main_layout.addLayout(top_bar)

        self.stages_layout = QHBoxLayout()
        self.stages_layout.setSpacing(10)
        self.main_layout.addLayout(self.stages_layout)
        
        line = QFrame(); line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"background-color: {COLORS['border']}; min-height: 1px; max-height: 1px; margin-top: 10px; margin-bottom: 10px;")
        self.main_layout.addWidget(line)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: none; background: transparent;")
        
        self.columns_widget = QWidget()
        self.columns_layout = QHBoxLayout(self.columns_widget)
        self.columns_layout.setContentsMargins(0, 0, 0, 0)
        self.columns_layout.setSpacing(15)
        self.columns_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_area.setWidget(self.columns_widget)
        
        self.main_layout.addWidget(self.scroll_area)

        self.days = ["السبت", "الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس"]
        self.day_layouts = {}

        for day in self.days:
            col_widget = QWidget()
            col_layout = QVBoxLayout(col_widget)
            col_layout.setContentsMargins(0, 0, 0, 0)
            col_layout.setSpacing(10)
            col_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            
            day_lbl = QLabel(day)
            day_lbl.setFixedHeight(40)
            day_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            day_lbl.setStyleSheet(f"background: {COLORS['card']}; border: 1px solid {COLORS['border']}; border-radius: 8px; color: {COLORS['primary']}; font-weight: bold;")
            col_layout.addWidget(day_lbl)
            
            lectures_container = QVBoxLayout()
            lectures_container.setSpacing(10)
            lectures_container.setAlignment(Qt.AlignmentFlag.AlignTop)
            col_layout.addLayout(lectures_container)
            
            col_layout.addStretch() # يحافظ على الأيام في الأعلى
            
            self.columns_layout.addWidget(col_widget, 1)
            self.day_layouts[day] = lectures_container

        self.update_stages_ui()

    def update_stages_ui(self):
        for btn in self.stage_buttons: btn.deleteLater()
        self.stage_buttons.clear()
        
        stages_count = int(self.settings.value("stages_count", 4))
        stage_names = ["المرحلة الأولى", "المرحلة الثانية", "المرحلة الثالثة", "المرحلة الرابعة", "المرحلة الخامسة", "المرحلة السادسة"]
        
        for i in range(stages_count):
            btn = QPushButton(stage_names[i])
            btn.setCheckable(True); btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"QPushButton {{ background: transparent; border: 1px solid {COLORS['border']}; padding: 10px 20px; border-radius: 8px; color: {COLORS['text_muted']}; font-weight: bold; }} QPushButton:checked {{ background: rgba(59,130,246,0.15); border: 1px solid {COLORS['primary']}; color: {COLORS['primary']}; }}")
            btn.clicked.connect(lambda _, s=stage_names[i], b=btn: self.select_stage(s, b))
            self.stages_layout.addWidget(btn)
            self.stage_buttons.append(btn)
            
        self.stages_layout.addStretch()
        if self.stage_buttons:
            self.stage_buttons[0].setChecked(True)
            self.select_stage(stage_names[0], self.stage_buttons[0])

    def select_stage(self, stage_name, btn):
        for b in self.stage_buttons: b.setChecked(b == btn)
        self.current_stage = stage_name
        self.load_schedule()

    def load_schedule(self):
        if not self.current_stage: return
        dept = self.settings.value("dept_name", "القسم العلمي")
        
        thread = FetchLecturesThread(dept, self.current_stage)
        thread.data_ready.connect(self.render_schedule)
        thread.finished.connect(thread.deleteLater)
        
        self.active_threads.append(thread)
        thread.finished.connect(lambda: self.active_threads.remove(thread) if thread in self.active_threads else None)
        thread.start()

    def render_schedule(self, lectures):
        self.columns_widget.setUpdatesEnabled(False)
        for day in self.days:
            layout = self.day_layouts[day]
            while layout.count():
                item = layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
                
        for lec in lectures:
            day = lec['day']
            if day in self.day_layouts:
                card = LectureCard(lec)
                card.edit_signal.connect(self.edit_lecture)
                card.delete_signal.connect(self.delete_lecture)
                self.day_layouts[day].addWidget(card)
                
        self.columns_widget.setUpdatesEnabled(True)

    def add_lecture(self):
        if not self.current_stage: return
        dept = self.settings.value("dept_name", "القسم العلمي")
        dlg = LectureDialog(dept, self.current_stage, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted: 
            # هنا نأخذ البيانات من النافذة ونحفظها في الجدول
            data = dlg.data_to_save
            thread = SaveLectureThread(data, False)
            thread.save_completed.connect(lambda ok, msg: self.load_schedule() if ok else QMessageBox.critical(self, "خطأ", msg))
            thread.finished.connect(thread.deleteLater)
            self.active_threads.append(thread)
            thread.finished.connect(lambda: self.active_threads.remove(thread) if thread in self.active_threads else None)
            thread.start()

    def edit_lecture(self, lec):
        dept = self.settings.value("dept_name", "القسم العلمي")
        dlg = LectureDialog(dept, self.current_stage, data=lec, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted: 
            data = dlg.data_to_save
            thread = SaveLectureThread(data, True)
            thread.save_completed.connect(lambda ok, msg: self.load_schedule() if ok else QMessageBox.critical(self, "خطأ", msg))
            thread.finished.connect(thread.deleteLater)
            self.active_threads.append(thread)
            thread.finished.connect(lambda: self.active_threads.remove(thread) if thread in self.active_threads else None)
            thread.start()

    def delete_lecture(self, lec_id):
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد من حذف هذه المحاضرة؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            thread = DeleteLectureThread(lec_id)
            thread.delete_completed.connect(lambda ok: self.load_schedule() if ok else None)
            thread.finished.connect(thread.deleteLater)
            
            self.active_threads.append(thread)
            thread.finished.connect(lambda: self.active_threads.remove(thread) if thread in self.active_threads else None)
            thread.start()

    def reload_settings(self):
        dept_name = self.settings.value("dept_name", "القسم العلمي")
        self.title_label.setText(f"جدول {dept_name}")
        self.update_stages_ui()

# ═══════════════════════════════════════════════════════════
# 7. النافذة الرئيسية
# ═══════════════════════════════════════════════════════════
class DashboardCard(QFrame):
    clicked = pyqtSignal(str)
    def __init__(self, title, desc, icon, page_name, parent=None):
        super().__init__(parent)
        self.page_name = page_name
        self.setFixedSize(300, 200)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"QFrame {{ background: {COLORS['card']}; border-radius: 20px; border: 1px solid {COLORS['border']}; }} QFrame:hover {{ background: {COLORS['card_hover']}; border: 1px solid {COLORS['primary']}; }}")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25); layout.setSpacing(10)

        icon_lbl = QLabel(icon); icon_lbl.setFont(QFont("Segoe UI Emoji", 36)); icon_lbl.setStyleSheet(f"color: {COLORS['primary']}; background: transparent; border: none;")
        title_lbl = QLabel(title); title_lbl.setFont(F(18)); title_lbl.setStyleSheet("color: white; background: transparent; border: none;")
        desc_lbl = QLabel(desc); desc_lbl.setFont(F(12, bold=False)); desc_lbl.setWordWrap(True); desc_lbl.setStyleSheet(f"color: {COLORS['text_muted']}; background: transparent; border: none;")
        
        layout.addWidget(icon_lbl); layout.addWidget(title_lbl); layout.addWidget(desc_lbl); layout.addStretch()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.clicked.emit(self.page_name)

class MainDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("NajiUniversity", "LectureManager")
        self.setWindowTitle("برنامج إدارة المحاضرات")
        self.resize(1300, 850)
        self.setStyleSheet(f"background: {COLORS['bg']}; color: {COLORS['text']};")
        
        central = QWidget(); self.setCentralWidget(central)
        self.particles = ParticleBackground(central); self.particles.lower()
        main_layout = QHBoxLayout(central); main_layout.setContentsMargins(0, 0, 0, 0); main_layout.setSpacing(0)

        self.stack = QStackedWidget()
        
        self.page_home = QWidget()
        home_layout = QVBoxLayout(self.page_home); home_layout.addStretch()
        welcome_lbl = QLabel("برنامج إدارة المحاضرات"); welcome_lbl.setFont(F(32)); welcome_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); welcome_lbl.setStyleSheet("color: white;")
        home_layout.addWidget(welcome_lbl)
        
        grid = QGridLayout(); grid.setSpacing(20)
        cards_data = [
            ("قوائم الحضور", "عرض سجلات الحضور", "📋", "attendance"),
            ("جدول القسم", "تعديل الجدول الأسبوعي", "📅", "schedule"),
            ("قائمة الطلبة", "إدارة الطلاب والبطاقات", "👥", "students"),
            ("التقارير", "تصدير التقارير", "📊", "reports"),
            ("قائمة المحاضرات", "إدارة القاعات والأساتذة", "🏫", "lectures"),
            ("المواد الدراسية", "إدارة المواد", "📚", "materials")
        ]
        row, col = 0, 0
        for title, desc, icon, page in cards_data:
            card = DashboardCard(title, desc, icon, page); card.clicked.connect(self.on_card_clicked)
            grid.addWidget(card, row, col); col += 1
            if col > 2: col = 0; row += 1
        home_layout.addLayout(grid); home_layout.addStretch()

        self.page_schedule = SchedulePage(self.settings)
        self.page_settings = SettingsPage(self.settings); self.page_settings.settings_changed.connect(self.page_schedule.reload_settings)

        self.stack.addWidget(self.page_home); self.stack.addWidget(self.page_schedule); self.stack.addWidget(self.page_settings)
        main_layout.addWidget(self.stack, 1)

        sidebar = QFrame(); sidebar.setFixedWidth(260); sidebar.setStyleSheet(f"background: rgba(15, 23, 42, 0.95); border-left: 1px solid {COLORS['border']};")
        sidebar_layout = QVBoxLayout(sidebar); sidebar_layout.setContentsMargins(20, 40, 20, 30)
        logo = QLabel("🏛️ جامعة الناجي"); logo.setFont(F(20)); logo.setStyleSheet("color: white; margin-bottom: 40px;"); logo.setAlignment(Qt.AlignmentFlag.AlignCenter); sidebar_layout.addWidget(logo)

        self.btn_home = self.create_sidebar_btn("الرئيسية", "🏠", True); self.btn_home.clicked.connect(lambda: self.switch_page(0, self.btn_home))
        self.btn_settings = self.create_sidebar_btn("الإعدادات", "⚙️"); self.btn_settings.clicked.connect(lambda: self.switch_page(2, self.btn_settings))
        btn_account = self.create_sidebar_btn("الحساب", "👤")
        
        sidebar_layout.addWidget(self.btn_home); sidebar_layout.addWidget(self.btn_settings); sidebar_layout.addWidget(btn_account); sidebar_layout.addStretch()
        main_layout.addWidget(sidebar)

    def create_sidebar_btn(self, text, icon, is_active=False):
        btn = QPushButton(f"{icon}  {text}"); btn.setFont(F(14)); btn.setFixedHeight(50); btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if is_active: btn.setStyleSheet(f"QPushButton {{ background: rgba(59,130,246,0.15); color: {COLORS['primary']}; border-radius: 12px; text-align: right; padding-right: 20px; border: 1px solid rgba(59,130,246,0.3); }}")
        else: btn.setStyleSheet(f"QPushButton {{ background: transparent; color: {COLORS['text_muted']}; border-radius: 12px; text-align: right; padding-right: 20px; border: 1px solid transparent; }} QPushButton:hover {{ background: rgba(255,255,255,0.05); color: white; }}")
        return btn

    def on_card_clicked(self, page_name):
        if page_name == "schedule": self.switch_page(1, None)
        else: QMessageBox.information(self, "قيد التطوير", f"صفحة ({page_name}) قيد الإنشاء.")

    def switch_page(self, index, btn):
        self.stack.setCurrentIndex(index)
        self.btn_home.setStyleSheet(f"QPushButton {{ background: transparent; color: {COLORS['text_muted']}; border-radius: 12px; text-align: right; padding-right: 20px; border: 1px solid transparent; }} QPushButton:hover {{ background: rgba(255,255,255,0.05); color: white; }}")
        self.btn_settings.setStyleSheet(f"QPushButton {{ background: transparent; color: {COLORS['text_muted']}; border-radius: 12px; text-align: right; padding-right: 20px; border: 1px solid transparent; }} QPushButton:hover {{ background: rgba(255,255,255,0.05); color: white; }}")
        if btn: btn.setStyleSheet(f"QPushButton {{ background: rgba(59,130,246,0.15); color: {COLORS['primary']}; border-radius: 12px; text-align: right; padding-right: 20px; border: 1px solid rgba(59,130,246,0.3); }}")

    def resizeEvent(self, e):
        super().resizeEvent(e); self.particles.setGeometry(0, 0, self.width(), self.height())

if __name__ == '__main__':
    app = QApplication(sys.argv); window = MainDashboard(); window.showMaximized(); sys.exit(app.exec())