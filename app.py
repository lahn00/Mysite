from flask import Flask, render_template_string, redirect, url_for, request, flash, session
from functools import wraps
import requests
import json
import os
from datetime import datetime
import re

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'

# إعدادات API
SMM_API_KEY = '21df17dc897e41b5cf41a3498c518209'
SMM_API_URL = 'https://smmlox.com/api/v2'

# إعدادات بوت التلجرام
TELEGRAM_BOT_TOKEN = '8438595858:AAGeiNYFr3Y8jcPI529X9Mh7zSi2nlzVY_s'
TELEGRAM_ADMIN_ID = '8438595858'

DATA_FILE = 'database.json'

# ======================= دوال قاعدة البيانات =======================
def load_data():
    if not os.path.exists(DATA_FILE):
        default_data = {
            'users': [
                {'id': 1, 'email': 'admin@admin.com', 'username': 'admin', 'password': 'admin123', 'balance': 1000, 'is_admin': True, 'created_at': datetime.now().isoformat()}
            ],
            'orders': [],
            'recharge_requests': [],
            'services': [],
            'next_user_id': 2,
            'next_order_id': 1,
            'next_recharge_id': 1,
            'next_service_id': 1
        }
        save_data(default_data)
        return default_data
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user_by_email(email):
    data = load_data()
    for user in data['users']:
        if user.get('email') == email:
            return user
    return None

def get_user_by_id(user_id):
    data = load_data()
    for user in data['users']:
        if user['id'] == user_id:
            return user
    return None

def create_user(email, username, password):
    data = load_data()
    user_id = data['next_user_id']
    new_user = {
        'id': user_id,
        'email': email,
        'username': username,
        'password': password,
        'balance': 0.0,
        'is_admin': False,
        'created_at': datetime.now().isoformat()
    }
    data['users'].append(new_user)
    data['next_user_id'] += 1
    save_data(data)
    return new_user

def add_balance(user_id, amount):
    data = load_data()
    for user in data['users']:
        if user['id'] == user_id:
            user['balance'] += amount
            save_data(data)
            return True
    return False

def deduct_balance(user_id, amount):
    data = load_data()
    for user in data['users']:
        if user['id'] == user_id:
            if user['balance'] >= amount:
                user['balance'] -= amount
                save_data(data)
                return True
            return False
    return False

def create_order(user_id, service_id, service_name, quantity, link, charge, api_order_id):
    data = load_data()
    order_id = data['next_order_id']
    new_order = {
        'id': order_id,
        'user_id': user_id,
        'service_id': service_id,
        'service_name': service_name,
        'quantity': quantity,
        'link': link,
        'charge': charge,
        'status': 'completed',
        'api_order_id': api_order_id,
        'created_at': datetime.now().isoformat()
    }
    data['orders'].append(new_order)
    data['next_order_id'] += 1
    save_data(data)
    return new_order

def get_user_orders(user_id):
    data = load_data()
    orders = [o for o in data['orders'] if o['user_id'] == user_id]
    return sorted(orders, key=lambda x: x['created_at'], reverse=True)

def create_recharge_request(user_id, amount, payment_method, card_number):
    data = load_data()
    req_id = data['next_recharge_id']
    new_req = {
        'id': req_id,
        'user_id': user_id,
        'amount': amount,
        'payment_method': payment_method,
        'card_number': card_number,
        'status': 'pending',
        'created_at': datetime.now().isoformat(),
        'completed_at': None
    }
    data['recharge_requests'].append(new_req)
    data['next_recharge_id'] += 1
    save_data(data)
    return new_req

def get_pending_recharge_requests():
    data = load_data()
    return [r for r in data['recharge_requests'] if r['status'] == 'pending']

def complete_recharge_request(req_id, amount):
    data = load_data()
    for req in data['recharge_requests']:
        if req['id'] == req_id and req['status'] == 'pending':
            req['status'] = 'completed'
            req['completed_at'] = datetime.now().isoformat()
            for user in data['users']:
                if user['id'] == req['user_id']:
                    user['balance'] += amount
                    break
            save_data(data)
            return True
    return False

def reject_recharge_request(req_id):
    data = load_data()
    for req in data['recharge_requests']:
        if req['id'] == req_id and req['status'] == 'pending':
            req['status'] = 'rejected'
            save_data(data)
            return True
    return False

def get_all_users():
    data = load_data()
    return data['users']

def get_all_services():
    data = load_data()
    return data.get('services', [])

def add_service(name, price, min_q, max_q, category):
    data = load_data()
    service_id = data['next_service_id']
    new_service = {
        'id': service_id,
        'name': name,
        'price': price,
        'min': min_q,
        'max': max_q,
        'category': category,
        'created_at': datetime.now().isoformat()
    }
    data['services'].append(new_service)
    data['next_service_id'] += 1
    save_data(data)
    return new_service

def delete_service(service_id):
    data = load_data()
    data['services'] = [s for s in data['services'] if s['id'] != service_id]
    save_data(data)
    return True

def is_admin(user_id):
    user = get_user_by_id(user_id)
    return user and user.get('is_admin', False)

# ======================= إنشاء Admin تلقائياً =======================
with app.app_context():
    data = load_data()
    
    admin_found = False
    for user in data['users']:
        if user.get('email') == 'admin@admin.com' or user.get('is_admin') == True:
            admin_found = True
            user['is_admin'] = True
            user['email'] = 'admin@admin.com'
            print(f"✅ Admin موجود: {user.get('username')}")
            break
    
    if not admin_found:
        new_admin = {
            'id': data['next_user_id'],
            'email': 'admin@admin.com',
            'username': 'مدير النظام',
            'password': 'admin123',
            'balance': 10000,
            'is_admin': True,
            'created_at': datetime.now().isoformat()
        }
        data['users'].append(new_admin)
        data['next_user_id'] += 1
        save_data(data)
        print("=" * 50)
        print("✅ تم إنشاء حساب Admin جديد!")
        print("📧 البريد: admin@admin.com")
        print("🔑 كلمة المرور: admin123")
        print("=" * 50)
    
    for user in data['users']:
        if 'email' not in user:
            user['email'] = user.get('username', 'user') + '@temp.com'
    save_data(data)

# ======================= دوال API =======================
def call_smm_api(action, params=None):
    data = {'key': SMM_API_KEY, 'action': action}
    if params:
        data.update(params)
    try:
        response = requests.post(SMM_API_URL, data=data, timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            return {'error': f'HTTP {response.status_code}'}
    except Exception as e:
        return {'error': str(e)}

def create_smm_order(service_id, link, quantity):
    params = {'service': service_id, 'link': link, 'quantity': quantity}
    result = call_smm_api('order', params)
    return result

def send_telegram_message(chat_id, message):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
        requests.post(url, data=payload, timeout=10)
        return True
    except:
        return False

def send_telegram_recharge_request(req_id, user, amount, payment_method, card_number):
    message = f"""🔔 <b>طلب شحن جديد!</b>

👤 المستخدم: {user['username']}
📧 البريد: {user['email']}
💰 المبلغ: ${amount} دولار
💳 طريقة الدفع: {payment_method}
🔢 رقم الكارت: {card_number}
🆔 رقم الطلب: {req_id}

للقبول: /accept_{req_id}
للرفض: /reject_{req_id}

لإضافة المبلغ يدوياً: /add_{req_id}_المبلغ"""
    return send_telegram_message(TELEGRAM_ADMIN_ID, message)

# ======================= دوال المساعدة =======================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('الرجاء تسجيل الدخول أولاً', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('الرجاء تسجيل الدخول أولاً', 'danger')
            return redirect(url_for('login'))
        if not is_admin(session['user_id']):
            flash('غير مصرح لك بالدخول', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# ======================= القوالب =======================
BASE_TEMPLATE = '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>خدمات سوشيال ميديا - العراق</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            font-family: 'Tahoma', 'Arial', sans-serif;
            min-height: 100vh;
        }
        .navbar {
            background: rgba(0,0,0,0.95) !important;
            backdrop-filter: blur(10px);
            box-shadow: 0 2px 20px rgba(0,0,0,0.3);
            padding: 15px 0;
        }
        .navbar-brand {
            font-size: 1.8rem;
            font-weight: bold;
            background: linear-gradient(45deg, #ffd89b, #c7e9fb);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .hero-section {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 30px;
            padding: 80px 40px;
            margin: 40px 0;
            text-align: center;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            animation: fadeInUp 0.8s ease;
        }
        .card {
            border: none;
            border-radius: 20px;
            transition: all 0.3s ease;
            background: white;
            overflow: hidden;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
        }
        .card:hover {
            transform: translateY(-10px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.2);
        }
        .service-card {
            background: linear-gradient(135deg, #fff 0%, #f8f9fa 100%);
            border-bottom: 4px solid #4361ee;
        }
        .btn-primary {
            background: linear-gradient(45deg, #4361ee, #3f37c9);
            border: none;
            border-radius: 30px;
            padding: 12px 30px;
            font-weight: bold;
            transition: all 0.3s;
        }
        .btn-primary:hover {
            transform: scale(1.05);
            box-shadow: 0 5px 20px rgba(67,97,238,0.4);
        }
        .balance-card {
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            color: white;
            border-radius: 25px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .balance-amount {
            font-size: 3.5rem;
            font-weight: bold;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
        }
        .table {
            background: white;
            border-radius: 20px;
            overflow: hidden;
        }
        .table thead {
            background: linear-gradient(45deg, #4361ee, #3f37c9);
            color: white;
        }
        footer {
            background: rgba(0,0,0,0.95);
            color: white;
            padding: 40px 0;
            margin-top: 60px;
            text-align: center;
        }
        .platform-icon {
            font-size: 3.5rem;
            margin-bottom: 20px;
            background: linear-gradient(45deg, #4361ee, #3f37c9);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        @keyframes fadeInUp {
            from {
                opacity: 0;
                transform: translateY(30px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }
        .fade-in {
            animation: fadeInUp 0.6s ease;
        }
        .alert {
            border-radius: 15px;
            border: none;
            animation: fadeInUp 0.3s ease;
        }
        .btn-success {
            background: linear-gradient(45deg, #4cc9f0, #4895ef);
            border: none;
            border-radius: 30px;
        }
        .payment-card {
            cursor: pointer;
            transition: all 0.3s;
        }
        .payment-card:hover {
            transform: scale(1.02);
        }
        .payment-card.selected {
            border: 3px solid #4361ee;
            background: #f0f3ff;
        }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark sticky-top">
        <div class="container">
            <a class="navbar-brand" href="/"><i class="fas fa-rocket"></i> عراق سوشيال</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav ms-auto">
                    <li class="nav-item"><a class="nav-link" href="/"><i class="fas fa-home"></i> الرئيسية</a></li>
                    {% if session.user_id %}
                        <li class="nav-item"><a class="nav-link" href="/dashboard"><i class="fas fa-chart-line"></i> لوحة التحكم</a></li>
                        <li class="nav-item"><a class="nav-link" href="/services"><i class="fas fa-cogs"></i> الخدمات</a></li>
                        <li class="nav-item"><a class="nav-link" href="/orders"><i class="fas fa-list"></i> طلباتي</a></li>
                        <li class="nav-item"><a class="nav-link" href="/recharge"><i class="fas fa-coins"></i> شحن الرصيد</a></li>
                        {% if session.is_admin %}
                            <li class="nav-item"><a class="nav-link" href="/admin"><i class="fas fa-user-shield"></i> الإدارة</a></li>
                        {% endif %}
                        <li class="nav-item"><a class="nav-link" href="/logout"><i class="fas fa-sign-out-alt"></i> خروج</a></li>
                    {% else %}
                        <li class="nav-item"><a class="nav-link" href="/login"><i class="fas fa-sign-in-alt"></i> دخول</a></li>
                        <li class="nav-item"><a class="nav-link" href="/register"><i class="fas fa-user-plus"></i> تسجيل</a></li>
                    {% endif %}
                </ul>
            </div>
        </div>
    </nav>
    
    <div class="container mt-4 fade-in">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% for category, message in messages %}
                <div class="alert alert-{{ category }} alert-dismissible fade show" role="alert">
                    <i class="fas fa-{% if category == 'success' %}check-circle{% elif category == 'danger' %}exclamation-circle{% else %}info-circle{% endif %}"></i>
                    {{ message }}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            {% endfor %}
        {% endwith %}
        
        {% block content %}{% endblock %}
    </div>
    
    <footer>
        <div class="container">
            <p>&copy; 2024 عراق سوشيال - جميع الحقوق محفوظة</p>
            <p>للتواصل: <i class="fab fa-telegram"></i> @IraqSocialBot</p>
        </div>
    </footer>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>'''

def render_with_template(content_template):
    return BASE_TEMPLATE.replace('{% block content %}{% endblock %}', content_template)

# ======================= المسارات =======================
@app.route('/')
def index():
    content = '''
<div class="hero-section">
    <h1 class="display-3 fw-bold">مرحباً بك في عراق سوشيال</h1>
    <p class="lead mt-3">أول منصة عراقية متخصصة بخدمات التواصل الاجتماعي</p>
    <p class="mt-2">✓ خدمات قانونية ✓ أسعار تنافسية ✓ دعم 24/7</p>
    <a href="/register" class="btn btn-light btn-lg mt-3"><i class="fas fa-user-plus"></i> ابدأ الآن مجاناً</a>
</div>

<div class="row text-center mt-5">
    <div class="col-md-3 mb-4">
        <div class="card p-4">
            <i class="fab fa-instagram platform-icon"></i>
            <h4>إنستغرام</h4>
            <p>متابعون، إعجابات، مشاهدات</p>
        </div>
    </div>
    <div class="col-md-3 mb-4">
        <div class="card p-4">
            <i class="fab fa-facebook platform-icon"></i>
            <h4>فيسبوك</h4>
            <p>لايكات، متابعين صفحات</p>
        </div>
    </div>
    <div class="col-md-3 mb-4">
        <div class="card p-4">
            <i class="fab fa-tiktok platform-icon"></i>
            <h4>تيك توك</h4>
            <p>مشاهدات، متابعين</p>
        </div>
    </div>
    <div class="col-md-3 mb-4">
        <div class="card p-4">
            <i class="fab fa-snapchat platform-icon"></i>
            <h4>سناب شات</h4>
            <p>مشاهدات، متابعين</p>
        </div>
    </div>
</div>

<div class="row mt-4">
    <div class="col-md-6">
        <div class="card p-4 text-center">
            <i class="fas fa-shield-alt fa-4x mb-3" style="color: #4361ee;"></i>
            <h4>خدمات قانونية 100%</h4>
            <p>جميع خدماتنا مصرح بها وقانونية</p>
        </div>
    </div>
    <div class="col-md-6">
        <div class="card p-4 text-center">
            <i class="fas fa-bolt fa-4x mb-3" style="color: #4361ee;"></i>
            <h4>تسليم فوري</h4>
            <p>تسليم الطلبات خلال دقائق</p>
        </div>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not email or not username or not password:
            flash('الرجاء إدخال جميع البيانات', 'danger')
            return redirect(url_for('register'))
        
        if not re.match(r'^[^\s@]+@([^\s@]+\.)+[^\s@]+$', email):
            flash('البريد الإلكتروني غير صحيح', 'danger')
            return redirect(url_for('register'))
        
        if get_user_by_email(email):
            flash('البريد الإلكتروني موجود مسبقاً', 'danger')
            return redirect(url_for('register'))
        
        create_user(email, username, password)
        flash('تم إنشاء الحساب بنجاح! يمكنك تسجيل الدخول الآن', 'success')
        return redirect(url_for('login'))
    
    content = '''
<div class="row justify-content-center">
    <div class="col-md-6">
        <div class="card p-4">
            <h2 class="text-center mb-4"><i class="fas fa-user-plus"></i> إنشاء حساب جديد</h2>
            <form method="post">
                <div class="mb-3">
                    <label><i class="fas fa-envelope"></i> البريد الإلكتروني</label>
                    <input type="email" name="email" class="form-control" required>
                </div>
                <div class="mb-3">
                    <label><i class="fas fa-user"></i> اسم المستخدم</label>
                    <input type="text" name="username" class="form-control" required>
                </div>
                <div class="mb-3">
                    <label><i class="fas fa-lock"></i> كلمة المرور</label>
                    <input type="password" name="password" class="form-control" required>
                </div>
                <button type="submit" class="btn btn-primary w-100">تسجيل</button>
            </form>
            <div class="text-center mt-3">
                <a href="/login">لديك حساب؟ تسجيل الدخول</a>
            </div>
        </div>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        
        if not email or not password:
            flash('الرجاء إدخال جميع البيانات', 'danger')
            return redirect(url_for('login'))
        
        user = get_user_by_email(email)
        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = user.get('is_admin', False)
            flash(f'مرحباً {user["username"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('البريد الإلكتروني أو كلمة المرور غير صحيحة', 'danger')
    
    content = '''
<div class="row justify-content-center">
    <div class="col-md-6">
        <div class="card p-4">
            <h2 class="text-center mb-4"><i class="fas fa-sign-in-alt"></i> تسجيل الدخول</h2>
            <form method="post">
                <div class="mb-3">
                    <label><i class="fas fa-envelope"></i> البريد الإلكتروني</label>
                    <input type="email" name="email" class="form-control" required>
                </div>
                <div class="mb-3">
                    <label><i class="fas fa-lock"></i> كلمة المرور</label>
                    <input type="password" name="password" class="form-control" required>
                </div>
                <button type="submit" class="btn btn-primary w-100">دخول</button>
            </form>
            <div class="text-center mt-3">
                <a href="/register">ليس لديك حساب؟ إنشاء حساب</a>
            </div>
        </div>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/logout')
def logout():
    session.clear()
    flash('تم تسجيل الخروج بنجاح', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user = get_user_by_id(session['user_id'])
    recent_orders = get_user_orders(user['id'])[:5]
    
    orders_html = ''
    for order in recent_orders:
        orders_html += f'''
        <tr>
            <td>{order['service_name']}</td>
            <td>{order['quantity']}</td>
            <td>${order['charge']}</td>
            <td>{order['created_at'][:19]}</td>
        </tr>
        '''
    
    if orders_html:
        table_body = orders_html
    else:
        table_body = '<tr><td colspan="4" class="text-center">لا توجد طلبات</td></tr>'
    
    content = f'''
<div class="balance-card text-center">
    <i class="fas fa-wallet fa-3x mb-3"></i>
    <h4>رصيدك الحالي</h4>
    <div class="balance-amount">${user['balance']}</div>
    <div class="mt-3">
        <a href="/recharge" class="btn btn-light me-2"><i class="fas fa-plus-circle"></i> شحن الرصيد</a>
        <a href="/services" class="btn btn-outline-light"><i class="fas fa-shopping-cart"></i> طلب خدمة</a>
    </div>
</div>

<div class="card p-4">
    <h4><i class="fas fa-history"></i> آخر 5 طلبات</h4>
    <div class="table-responsive">
        <table class="table table-hover">
            <thead>
                <tr>
                    <th>الخدمة</th>
                    <th>الكمية</th>
                    <th>السعر</th>
                    <th>التاريخ</th>
                </tr>
            </thead>
            <tbody>
                {table_body}
            </tbody>
        </table>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/services')
@login_required
def services():
    services = get_all_services()
    
    if not services:
        flash('لا توجد خدمات متاحة حالياً، يرجى إضافتها من لوحة الإدارة', 'warning')
        content = '<div class="card p-4 text-center"><h4>لا توجد خدمات</h4><p>يرجى التواصل مع المسؤول لإضافة الخدمات</p></div>'
        return render_template_string(render_with_template(content))
    
    services_html = ''
    for service in services:
        services_html += f'''
        <div class="col-md-4 mb-4">
            <div class="card service-card h-100">
                <div class="card-body">
                    <h5 class="card-title"><i class="fas fa-tag"></i> {service['name']}</h5>
                    <p class="card-text">
                        <strong><i class="fas fa-dollar-sign"></i> السعر:</strong> ${service['price']}/1000<br>
                        <strong><i class="fas fa-sort-amount-down"></i> الحد الأدنى:</strong> {service['min']}<br>
                        <strong><i class="fas fa-sort-amount-up"></i> الحد الأقصى:</strong> {service['max']}<br>
                        <strong><i class="fas fa-tag"></i> القسم:</strong> {service['category']}
                    </p>
                    <a href="/order/{service['id']}" class="btn btn-primary w-100">
                        <i class="fas fa-shopping-cart"></i> طلب الخدمة
                    </a>
                </div>
            </div>
        </div>
        '''
    
    content = f'''
<div class="d-flex justify-content-between align-items-center mb-4">
    <h2><i class="fas fa-cogs"></i> الخدمات المتاحة</h2>
    <span class="badge bg-primary fs-6">{len(services)} خدمة</span>
</div>
<div class="row">
    {services_html}
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/order/<int:service_id>', methods=['GET', 'POST'])
@login_required
def order(service_id):
    user = get_user_by_id(session['user_id'])
    services = get_all_services()
    service = None
    for s in services:
        if s['id'] == service_id:
            service = s
            break
    
    if not service:
        flash('الخدمة غير موجودة', 'danger')
        return redirect(url_for('services'))
    
    if request.method == 'POST':
        link = request.form.get('link', '').strip()
        quantity_str = request.form.get('quantity', '')
        
        if not link:
            flash('الرجاء إدخال الرابط', 'danger')
            return redirect(url_for('order', service_id=service_id))
        
        if not quantity_str or not quantity_str.isdigit():
            flash('الرجاء إدخال كمية صحيحة', 'danger')
            return redirect(url_for('order', service_id=service_id))
        
        quantity = int(quantity_str)
        
        if quantity < service['min'] or quantity > service['max']:
            flash(f'الكمية يجب أن تكون بين {service["min"]} و {service["max"]}', 'danger')
            return redirect(url_for('order', service_id=service_id))
        
        cost = (service['price'] * quantity) / 1000.0
        
        if user['balance'] < cost:
            flash(f'رصيدك غير كافٍ. المطلوب: ${cost}', 'danger')
            return redirect(url_for('order', service_id=service_id))
        
        smm_response = create_smm_order(service_id, link, quantity)
        
        if 'error' in smm_response:
            flash(f'خطأ من الخدمة: {smm_response["error"]}', 'danger')
            return redirect(url_for('order', service_id=service_id))
        
        deduct_balance(user['id'], cost)
        create_order(user['id'], service_id, service['name'], quantity, link, cost, str(smm_response.get('order', '')))
        
        flash(f'✅ تم تقديم الطلب بنجاح! تم خصم ${cost} من رصيدك', 'success')
        return redirect(url_for('orders_history'))
    
    content = f'''
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card p-4">
            <h2 class="mb-3"><i class="fas fa-shopping-cart"></i> طلب خدمة: {service['name']}</h2>
            <div class="alert alert-info">
                <i class="fas fa-info-circle"></i> السعر: ${service['price']} لكل 1000 | الحد الأدنى: {service['min']} | الحد الأقصى: {service['max']}
            </div>
            <form method="post">
                <div class="mb-3">
                    <label><i class="fas fa-link"></i> الرابط</label>
                    <input type="text" name="link" class="form-control" required placeholder="https://www.instagram.com/p/...">
                </div>
                <div class="mb-3">
                    <label><i class="fas fa-sort-numeric-up"></i> الكمية</label>
                    <input type="number" name="quantity" class="form-control" min="{service['min']}" max="{service['max']}" required>
                </div>
                <div class="alert alert-success">
                    <i class="fas fa-wallet"></i> رصيدك الحالي: <strong>${user['balance']}</strong>
                </div>
                <button type="submit" class="btn btn-primary w-100"><i class="fas fa-check-circle"></i> تأكيد الطلب</button>
            </form>
        </div>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/orders')
@login_required
def orders_history():
    user = get_user_by_id(session['user_id'])
    orders = get_user_orders(user['id'])
    
    orders_html = ''
    for order in orders:
        orders_html += f'''
        <tr>
            <td>{order['service_name']}</td>
            <td><small>{order['link'][:50]}...</small></td>
            <td>{order['quantity']}</td>
            <td>${order['charge']}</td>
            <td><span class="badge bg-success">{order['status']}</span></td>
            <td>{order['created_at'][:19]}</td>
        </tr>
        '''
    
    if orders_html:
        table_body = orders_html
    else:
        table_body = '<tr><td colspan="6" class="text-center">لا توجد طلبات</td></tr>'
    
    content = f'''
<div class="card p-4">
    <h2><i class="fas fa-list"></i> سجل طلباتي</h2>
    <div class="table-responsive mt-3">
        <table class="table table-hover">
            <thead>
                <tr>
                    <th>الخدمة</th>
                    <th>الرابط</th>
                    <th>الكمية</th>
                    <th>التكلفة</th>
                    <th>الحالة</th>
                    <th>التاريخ</th>
                </tr>
            </thead>
            <tbody>
                {table_body}
            </tbody>
        </table>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/recharge', methods=['GET', 'POST'])
@login_required
def recharge():
    if request.method == 'POST':
        amount_str = request.form.get('amount', '')
        payment_method = request.form.get('payment_method', '')
        card_number = request.form.get('card_number', '').strip()
        
        if not amount_str or not payment_method or not card_number:
            flash('الرجاء إدخال جميع البيانات', 'danger')
            return redirect(url_for('recharge'))
        
        try:
            amount = float(amount_str)
        except:
            flash('الرجاء إدخال مبلغ صحيح', 'danger')
            return redirect(url_for('recharge'))
        
        if amount <= 0:
            flash('المبلغ يجب أن يكون أكبر من صفر', 'danger')
            return redirect(url_for('recharge'))
        
        user = get_user_by_id(session['user_id'])
        req = create_recharge_request(session['user_id'], amount, payment_method, card_number)
        
        send_telegram_recharge_request(req['id'], user, amount, payment_method, card_number)
        
        flash('✅ تم إرسال طلب الشحن. سيتم مراجعته من قبل الإدارة', 'success')
        return redirect(url_for('dashboard'))
    
    content = '''
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card p-4">
            <h2 class="text-center mb-4"><i class="fas fa-coins"></i> شحن الرصيد</h2>
            <div class="alert alert-info">
                <i class="fas fa-info-circle"></i> اختر طريقة الدفع وأدخل رقم الكارت الخاص بك
            </div>
            
            <form method="post" id="rechargeForm">
                <div class="mb-3">
                    <label><i class="fas fa-dollar-sign"></i> المبلغ (دولار)</label>
                    <input type="number" name="amount" class="form-control" step="1" min="5" required placeholder="مثال: 10">
                </div>
                
                <div class="mb-3">
                    <label><i class="fas fa-credit-card"></i> طريقة الدفع</label>
                    <div class="row mt-2">
                        <div class="col-md-6 mb-2">
                            <div class="card payment-card p-3 text-center" onclick="selectPayment('asiacell')">
                                <i class="fas fa-sim-card fa-2x mb-2"></i>
                                <h5>اسياسيل</h5>
                                <small>AsiaCell</small>
                                <input type="radio" name="payment_method" value="asiacell" class="d-none" id="asiacell_radio">
                            </div>
                        </div>
                        <div class="col-md-6 mb-2">
                            <div class="card payment-card p-3 text-center" onclick="selectPayment('zain')">
                                <i class="fas fa-sim-card fa-2x mb-2"></i>
                                <h5>زين العراق</h5>
                                <small>Zain Iraq</small>
                                <input type="radio" name="payment_method" value="zain" class="d-none" id="zain_radio">
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="mb-3">
                    <label><i class="fas fa-qrcode"></i> رقم الكارت</label>
                    <input type="text" name="card_number" class="form-control" required placeholder="أدخل رقم الكارت المرسل">
                    <div class="form-text">سيتم إرسال هذا الرقم للمسؤول للتحقق منه</div>
                </div>
                
                <button type="submit" class="btn btn-success w-100"><i class="fas fa-paper-plane"></i> إرسال طلب الشحن</button>
            </form>
        </div>
    </div>
</div>

<script>
function selectPayment(method) {
    document.querySelectorAll('.payment-card').forEach(card => {
        card.classList.remove('selected');
    });
    event.currentTarget.classList.add('selected');
    document.getElementById(method + '_radio').checked = true;
}
</script>
'''
    return render_template_string(render_with_template(content))

@app.route('/admin')
@admin_required
def admin_panel():
    users = get_all_users()
    services = get_all_services()
    recharge_reqs = get_pending_recharge_requests()
    
    users_html = ''
    for u in users:
        users_html += f'<option value="{u["id"]}">{u["username"]} ({u["email"]}) - ${u["balance"]}</option>'
    
    services_html = ''
    for s in services:
        services_html += f'''
        <tr>
            <td>{s["name"]}</td>
            <td>${s["price"]}</td>
            <td>{s["min"]}</td>
            <td>{s["max"]}</td>
            <td>{s["category"]}</td>
            <td>
                <form method="post" action="/admin/delete_service/{s['id']}" style="display:inline;" onsubmit="return confirm('هل أنت متأكد؟')">
                    <button type="submit" class="btn btn-sm btn-danger"><i class="fas fa-trash"></i> حذف</button>
                </form>
            </td>
        </tr>
        '''
    
    reqs_html = ''
    for req in recharge_reqs:
        user = get_user_by_id(req['user_id'])
        username = user['username'] if user else str(req['user_id'])
        payment_method = req.get('payment_method', 'غير محدد')
        card_number = req.get('card_number', 'غير موجود')
        reqs_html += f'''
        <tr>
            <td>{username}</td>
            <td>${req['amount']}</td>
            <td>{payment_method}</td>
            <td>{card_number}</td>
            <td>{req['created_at'][:19]}</td>
            <td>
                <form method="post" action="/admin/complete_recharge/{req['id']}" style="display:inline;">
                    <input type="number" name="amount" placeholder="المبلغ" step="1" required style="width:100px;">
                    <button type="submit" class="btn btn-sm btn-success"><i class="fas fa-check"></i> قبول</button>
                </form>
                <form method="post" action="/admin/reject_recharge/{req['id']}" style="display:inline;">
                    <button type="submit" class="btn btn-sm btn-danger"><i class="fas fa-times"></i> رفض</button>
                </form>
            </td>
        </tr>
        '''
    
    if services_html:
        services_table = services_html
    else:
        services_table = '｜DSML｜<td colspan="6" class="text-center">لا توجد خدمات</td></tr>'
    
    if reqs_html:
        reqs_table = reqs_html
    else:
        reqs_table = '<tr><td colspan="6" class="text-center">لا توجد طلبات معلقة</td></tr>'
    
    content = f'''
<div class="card p-4">
    <h2><i class="fas fa-user-shield"></i> لوحة الإدارة</h2>
    
    <ul class="nav nav-tabs mt-4" id="myTab" role="tablist">
        <li class="nav-item">
            <button class="nav-link active" data-bs-toggle="tab" data-bs-target="#recharge">طلبات الشحن</button>
        </li>
        <li class="nav-item">
            <button class="nav-link" data-bs-toggle="tab" data-bs-target="#services">الخدمات</button>
        </li>
        <li class="nav-item">
            <button class="nav-link" data-bs-toggle="tab" data-bs-target="#users">المستخدمين</button>
        </li>
    </ul>
    
    <div class="tab-content mt-3">
        <div class="tab-pane fade show active" id="recharge">
            <h3><i class="fas fa-clock"></i> طلبات الشحن المعلقة</h3>
            <div class="table-responsive">
                <table class="table">
                    <thead class="table-dark">
                        <tr>
                            <th>المستخدم</th>
                            <th>المبلغ</th>
                            <th>الدفع</th>
                            <th>رقم الكارت</th>
                            <th>التاريخ</th>
                            <th>إجراء</th>
                        </tr>
                    </thead>
                    <tbody>
                        {reqs_table}
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="tab-pane fade" id="services">
            <h3><i class="fas fa-plus-circle"></i> إضافة خدمة جديدة</h3>
            <form method="post" action="/admin/add_service" class="row g-3 mb-4">
                <div class="col-md-4">
                    <input type="text" name="name" class="form-control" placeholder="اسم الخدمة" required>
                </div>
                <div class="col-md-2">
                    <input type="number" name="price" class="form-control" placeholder="السعر لكل 1000" step="0.01" required>
                </div>
                <div class="col-md-2">
                    <input type="number" name="min" class="form-control" placeholder="الحد الأدنى" required>
                </div>
                <div class="col-md-2">
                    <input type="number" name="max" class="form-control" placeholder="الحد الأقصى" required>
                </div>
                <div class="col-md-2">
                    <select name="category" class="form-select" required>
                        <option value="">القسم</option>
                        <option value="Instagram">إنستغرام</option>
                        <option value="Facebook">فيسبوك</option>
                        <option value="TikTok">تيك توك</option>
                        <option value="Snapchat">سناب شات</option>
                    </select>
                </div>
                <div class="col-md-12">
                    <button type="submit" class="btn btn-primary w-100"><i class="fas fa-save"></i> إضافة خدمة</button>
                </div>
            </form>
            
            <h3 class="mt-4">الخدمات الحالية</h3>
            <div class="table-responsive">
                <table class="table">
                    <thead class="table-dark">
                        <tr>
                            <th>الاسم</th>
                            <th>السعر</th>
                            <th>الحد الأدنى</th>
                            <th>الحد الأقصى</th>
                            <th>القسم</th>
                            <th>إجراء</th>
                        </tr>
                    </thead>
                    <tbody>
                        {services_table}
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="tab-pane fade" id="users">
            <h3><i class="fas fa-users"></i> إدارة المستخدمين</h3>
            <form method="post" action="/admin/add_balance" class="row g-3 mb-4">
                <div class="col-md-6">
                    <select name="user_id" class="form-select" required>
                        <option value="">اختر المستخدم</option>
                        {users_html}
                    </select>
                </div>
                <div class="col-md-4">
                    <input type="number" name="amount" class="form-control" placeholder="المبلغ $" step="1" required>
                </div>
                <div class="col-md-2">
                    <button type="submit" class="btn btn-success w-100"><i class="fas fa-plus-circle"></i> إضافة رصيد</button>
                </div>
            </form>
            
            <div class="table-responsive">
                <table class="table">
                    <thead class="table-dark">
                        <tr>
                            <th>المستخدم</th>
                            <th>البريد</th>
                            <th>الرصيد</th>
                            <th>تاريخ التسجيل</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join([f'<tr><td>{u["username"]}</td><td>{u["email"]}</td><td>${u["balance"]}</td><td>{u["created_at"][:19]}</td></tr>' for u in users])}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
</div>
'''
    return render_template_string(render_with_template(content))

@app.route('/admin/add_service', methods=['POST'])
@admin_required
def add_service_route():
    name = request.form.get('name', '').strip()
    price = float(request.form.get('price', 0))
    min_q = int(request.form.get('min', 1))
    max_q = int(request.form.get('max', 10000))
    category = request.form.get('category', '')
    
    if not name or price <= 0:
        flash('بيانات غير صحيحة', 'danger')
        return redirect(url_for('admin_panel'))
    
    add_service(name, price, min_q, max_q, category)
    flash('تم إضافة الخدمة بنجاح', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/delete_service/<int:service_id>', methods=['POST'])
@admin_required
def delete_service_route(service_id):
    delete_service(service_id)
    flash('تم حذف الخدمة', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/add_balance', methods=['POST'])
@admin_required
def add_balance_route():
    user_id = int(request.form.get('user_id'))
    amount = float(request.form.get('amount', 0))
    
    if add_balance(user_id, amount):
        flash('تم إضافة الرصيد بنجاح', 'success')
    else:
        flash('المستخدم غير موجود', 'danger')
    return redirect(url_for('admin_panel'))

@app.route('/admin/complete_recharge/<int:req_id>', methods=['POST'])
@admin_required
def complete_recharge_route(req_id):
    amount = float(request.form.get('amount', 0))
    if complete_recharge_request(req_id, amount):
        flash('تم إكمال طلب الشحن', 'success')
    else:
        flash('طلب الشحن غير موجود', 'danger')
    return redirect(url_for('admin_panel'))

@app.route('/admin/reject_recharge/<int:req_id>', methods=['POST'])
@admin_required
def reject_recharge_route(req_id):
    if reject_recharge_request(req_id):
        flash('تم رفض طلب الشحن', 'danger')
    else:
        flash('طلب الشحن غير موجود', 'danger')
    return redirect(url_for('admin_panel'))

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 تشغيل منصة عراق سوشيال...")
    print("📧 البريد: admin@admin.com")
    print("🔑 كلمة المرور: admin123")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)