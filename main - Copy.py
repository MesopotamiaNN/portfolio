from flask import Flask, jsonify, render_template_string
import time

app = Flask(__name__)

# هذه الحالة تتغير فقط عند تمرير البطاقة
state = {"status": "waiting", "name": "", "id": ""}

HTML = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>ماسح الحضور</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; font-family: 'Segoe UI', sans-serif; }
        body {
            width: 100vw; height: 100vh; display: flex; flex-direction: column;
            justify-content: center; align-items: center;
            background: linear-gradient(135deg, #0f172a, #1e3a8a);
            color: white; overflow: hidden; transition: background 0.5s;
        }
        
        .card {
            background: rgba(255,255,255,0.1); backdrop-filter: blur(20px);
            border: 2px solid rgba(255,255,255,0.2); border-radius: 30px;
            padding: 60px 100px; text-align: center;
            box-shadow: 0 20px 50px rgba(0,0,0,0.5);
        }

        h1 { font-size: 4rem; margin-bottom: 20px; }
        .icon { font-size: 8rem; margin-bottom: 20px; animation: pulse 2s infinite; }
        .name { font-size: 6rem; font-weight: bold; color: #10b981; text-shadow: 0 0 30px rgba(16,185,129,0.5); }
        
        @keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.5; } 100% { opacity: 1; } }
        
        /* حالة النجاح */
        .success-bg { background: linear-gradient(135deg, #064e3b, #047857); }
    </style>
</head>
<body id="main-body">
    <div class="card">
        <div class="icon" id="icon">🪪</div>
        <h1 id="title">مرر بطاقتك هنا</h1>
        <div class="name" id="name"></div>
    </div>

    <script>
        async function check() {
            const res = await fetch('/api/state');
            const data = await res.json();
            
            if (data.status === 'success') {
                document.getElementById('main-body').classList.add('success-bg');
                document.getElementById('icon').innerText = '✅';
                document.getElementById('title').innerText = 'تم تسجيل الحضور';
                document.getElementById('name').innerText = data.name;
            } else {
                document.getElementById('main-body').classList.remove('success-bg');
                document.getElementById('icon').innerText = '🪪';
                document.getElementById('title').innerText = 'مرر بطاقتك هنا';
                document.getElementById('name').innerText = '';
            }
        }
        setInterval(check, 500); // يفحص الحالة كل نصف ثانية
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(HTML)

@app.route('/api/state')
def get_state():
    return jsonify(state)

# هذا الرابط هو الذي سيستدعيه كود الـ RFID الحقيقي عند تمرير البطاقة
@app.route('/api/scan/<student_id>/<name>')
def scan(student_id, name):
    global state
    state = {"status": "success", "name": name, "id": student_id}
    
    # هنا يتم حفظ البيانات في Supabase أو SQLite فوراً
    print(f"تم تسجيل الطالب: {name} - الرقم: {student_id}")
    
    # إعادة الشاشة لوضع الانتظار بعد 3 ثواني
    def reset():
        time.sleep(3)
        global state
        state = {"status": "waiting", "name": "", "id": ""}
    
    import threading
    threading.Thread(target=reset).start()
    return "OK"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)