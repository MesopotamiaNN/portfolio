from flask import Flask, request, jsonify, render_template
import sqlite3
import threading
import time
import os
import csv
from datetime import datetime
from supabase import create_client

app = Flask(__name__)

SUPABASE_URL = "https://ewivzdrrujuwhkuqqgei.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV3aXZ6ZHJydWp1d2hrdXFxZ2VpIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODk1OTMwNDQsImV4cCI6MjEwNTE2OTA0NH0.ng8N-08Pl2SOr42Dw01fLSG6n8C17BNTG5XDVPdisM8"
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def init_db():
    conn = sqlite3.connect('local_attendance.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS students 
                 (id_number TEXT PRIMARY KEY, reg_id TEXT, name TEXT, dept TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS attendance 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, student_id TEXT, student_name TEXT, 
                  dept TEXT, timestamp TEXT, synced INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════
# المزامنة في الخلفية
# ═══════════════════════════════════════════════════════════
def sync_data():
    while True:
        try:
            students = supabase.table("students").select("id_number, reg_id, name, dept").execute()
            if students.data:
                conn = sqlite3.connect('local_attendance.db')
                c = conn.cursor()
                for s in students.data:
                    c.execute("INSERT OR REPLACE INTO students (id_number, reg_id, name, dept) VALUES (?, ?, ?, ?)",
                              (s.get('id_number'), s.get('reg_id'), s.get('name'), s.get('dept')))
                conn.commit(); conn.close()

            conn = sqlite3.connect('local_attendance.db')
            c = conn.cursor()
            c.execute("SELECT id, student_id, student_name, dept, timestamp FROM attendance WHERE synced = 0")
            unsynced = c.fetchall()
            if unsynced:
                for row in unsynced:
                    local_id, s_id, s_name, dept, ts = row
                    supabase.table("attendance").insert({
                        "student_id": s_id, "student_name": s_name, "dept": dept, 
                        "hall_id": "القاعة الذكية", "timestamp": ts
                    }).execute()
                    c.execute("UPDATE attendance SET synced = 1 WHERE id = ?", (local_id,))
                conn.commit()
            conn.close()
        except Exception: pass
        time.sleep(30)

# ═══════════════════════════════════════════════════════════
# المسارات (API)
# ═══════════════════════════════════════════════════════════
@app.route('/')
def home(): return render_template('index.html')

@app.route('/api/stats')
def stats():
    conn = sqlite3.connect('local_attendance.db')
    c = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("SELECT COUNT(*) FROM attendance WHERE timestamp LIKE ?", (f"{today}%",))
    today_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM students")
    total_students = c.fetchone()[0]
    conn.close()
    return jsonify({"today_count": today_count, "total_students": total_students})

@app.route('/api/scan', methods=['POST'])
def scan():
    uid = request.json.get('uid')
    conn = sqlite3.connect('local_attendance.db')
    c = conn.cursor()
    c.execute("SELECT reg_id, name, dept FROM students WHERE id_number = ?", (uid,))
    student = c.fetchone()
    
    if not student:
        conn.close()
        return jsonify({"status": "error", "msg": "البطاقة غير مسجلة"})
    
    reg_id, name, dept = student
    now = datetime.now().isoformat()
    
    # منع التكرار لنفس الطالب في نفس الدقيقة
    c.execute("SELECT id FROM attendance WHERE student_id = ? AND timestamp LIKE ?", (reg_id, f"{now[:16]}%"))
    if c.fetchone():
        conn.close()
        return jsonify({"status": "error", "msg": "تم تسجيل الحضور مسبقاً"})

    c.execute("INSERT INTO attendance (student_id, student_name, dept, timestamp) VALUES (?, ?, ?, ?)", (reg_id, name, dept, now))
    conn.commit(); conn.close()
    return jsonify({"status": "success", "name": name, "dept": dept, "reg_id": reg_id})

@app.route('/api/add_student', methods=['POST'])
def add_student():
    data = request.json
    try:
        conn = sqlite3.connect('local_attendance.db')
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO students (id_number, reg_id, name, dept) VALUES (?, ?, ?, ?)",
                  (data['id_number'], data['reg_id'], data['name'], data['dept']))
        conn.commit(); conn.close()
        
        # محاولة الرفع لسوبايبس فوراً (إذا توفر إنترنت)
        try:
            supabase.table("students").insert(data).execute()
        except: pass
        
        return jsonify({"status": "success", "msg": "تمت إضافة الطالب بنجاح"})
    except Exception as e:
        return jsonify({"status": "error", "msg": str(e)})

@app.route('/api/export_usb')
def export_usb():
    # 1. تجهيز البيانات
    conn = sqlite3.connect('local_attendance.db')
    c = conn.cursor()
    c.execute("SELECT student_id, student_name, dept, timestamp FROM attendance ORDER BY timestamp DESC")
    records = c.fetchall()
    conn.close()

    if not records:
        return jsonify({"status": "error", "msg": "لا توجد سجلات للتصدير"})

    # 2. إنشاء ملف CSV
    filename = f"attendance_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    temp_path = os.path.join("/tmp", filename)
    
    with open(temp_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['رقم الطالب', 'اسم الطالب', 'القسم', 'الوقت والتاريخ'])
        writer.writerows(records)

    # 3. البحث عن فلاش ميموري (مسارات الراسبيري باي الشائعة)
    usb_paths = ['/media/pi', '/media', '/mnt', '/run/media/pi']
    found_usb = None
    for path in usb_paths:
        if os.path.exists(path):
            # البحث عن أول مجلد داخل مسار الفلاش
            for item in os.listdir(path):
                full_path = os.path.join(path, item)
                if os.path.isdir(full_path):
                    found_usb = full_path
                    break
        if found_usb: break

    if found_usb:
        try:
            import shutil
            shutil.copy(temp_path, os.path.join(found_usb, filename))
            return jsonify({"status": "success", "msg": f"تم الحفظ في الفلاش: {filename}"})
        except Exception as e:
            return jsonify({"status": "error", "msg": f"فشل النسخ للفلاش: {e}"})
    else:
        return jsonify({"status": "error", "msg": "لم يتم العثور على فلاش ميموري متصل"})

if __name__ == '__main__':
    init_db()
    threading.Thread(target=sync_data, daemon=True).start()
    app.run(host='0.0.0.0', port=5000)