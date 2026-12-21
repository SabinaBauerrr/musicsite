import secrets
import hmac
import re
import os
import uuid
import requests
from urllib.parse import urljoin
from decimal import Decimal
from pathlib import Path
from flask import send_from_directory
from werkzeug.utils import secure_filename
import psycopg2
from flask import Blueprint, session, request, redirect, url_for, render_template, abort, flash
from werkzeug.security import check_password_hash, generate_password_hash

def create_student(query):

    def api(method, path, **kwargs):
        return requests.request(
            method,
            'https://api.yookassa.ru/v3/' + path,
            auth=(os.environ['YOOKASSA_SHOP_ID'], os.environ['YOOKASSA_SECRET_KEY']),
            timeout=(10, 25),
            **kwargs
        )
    bp = Blueprint('student', __name__, url_prefix='/student')

    @bp.before_request
    def protect():
        if request.endpoint not in ('student.login', 'student.register') and (not session.get('student_id')):
            return redirect(url_for('student.login'))
        if request.method == 'POST' and (not hmac.compare_digest(request.form.get('csrf', ''), session.get('student_csrf', '!'))):
            abort(400)

    @bp.route('/login', methods=['GET', 'POST'])
    def login():
        error = None
        if request.method == 'POST':
            rows = query(
                'SELECT id,password_hash FROM students WHERE lower(email)=lower(%s)',
                (request.form.get('email', '').strip(),)
            )
            if len(rows) == 1 and rows[0][1] and check_password_hash(rows[0][1], request.form.get('password', '')):
                session.clear()
                session['student_id'] = rows[0][0]
                session['student_csrf'] = secrets.token_urlsafe(32)
                return redirect(url_for('student.dashboard'))
            error = 'Неверный email или пароль. Обратись к преподавателю.'
        session.setdefault('student_csrf', secrets.token_urlsafe(32))
        return render_template('student.html', login=True, error=error)

    @bp.route('/register', methods=['GET', 'POST'])
    def register():
        if session.get('student_id'):
            return redirect(url_for('student.dashboard'))
        session.setdefault('student_csrf', secrets.token_urlsafe(32))
        error = None
        if request.method == 'POST':
            first = request.form.get('first_name', '').strip()
            last = request.form.get('last_name', '').strip()
            name = f'{last} {first}'.strip()
            email = request.form.get('email', '').strip().lower()
            phone = request.form.get('phone', '').strip()
            password = request.form.get('password', '')
            if not (first and last and (2 <= len(name) <= 150) and (len(email) <= 150) and re.fullmatch('[^@\\s]+@[^@\\s]+\\.[^@\\s]+', email) and (len(phone) <= 30)):
                error = 'Проверь имя, email и телефон.'
            elif not 8 <= len(password) <= 128:
                error = 'Пароль должен содержать от 8 до 128 символов.'
            elif password != request.form.get('confirm', ''):
                error = 'Пароли не совпадают.'
            else:
                try:
                    rows = query(
                        (
                            'INSERT INTO students(full_name,email,phone,password_hash,first_name,last_name) '
                            'SELECT %s,%s,%s,%s,%s,%s WHERE NOT EXISTS (SELECT 1 FROM students WHERE '
                            'lower(email)=%s) ON CONFLICT(email) DO NOTHING RETURNING id'
                        ),
                        (name, email, phone or None, generate_password_hash(password), first, last, email)
                    )
                    if rows:
                        session.clear()
                        session['student_id'] = rows[0][0]
                        session['student_csrf'] = secrets.token_urlsafe(32)
                        return redirect(url_for('student.dashboard'))
                    error = 'Этот email уже зарегистрирован. Войди или обратись к преподавателю.'
                except psycopg2.Error:
                    error = 'Не удалось зарегистрироваться. Попробуй позже.'
        return render_template('student.html', register=True, error=error)

    @bp.get('/')
    def dashboard():
        sid = session['student_id']
        people = query("SELECT COALESCE(first_name,'') FROM students WHERE id=%s", (sid,))
        if not people:
            session.clear()
            return redirect(url_for('student.login'))
        return render_template(
            'student.html',
            name=people[0][0],
            catalog=query('SELECT id,title,price,lessons_count,duration_days FROM subscriptions ORDER BY id'),
            plans=query(
                (
                    'SELECT s.title,s.lessons_count,get_remaining_lessons(e.id),CASE WHEN '
                    "e.status='active' AND EXISTS (SELECT 1 FROM v_student_debts v WHERE "
                    "v.enrollment_id=e.id AND v.debt>0) THEN 'pending' ELSE e.status END FROM enrollments "
                    'e JOIN subscriptions s ON s.id=e.subscription_id WHERE e.student_id=%s ORDER BY e.id '
                    'DESC'
                ),
                (sid,)
            ),
            lessons=query(
                (
                    'SELECT l.lesson_date,l.lesson_time,l.format,l.status FROM lessons l JOIN enrollments '
                    'e ON e.id=l.enrollment_id WHERE e.student_id=%s AND e.status IN '
                    "('active','completed','expired') AND EXISTS (SELECT 1 FROM v_student_debts v WHERE "
                    'v.enrollment_id=e.id AND v.debt<=0) ORDER BY l.lesson_date,l.lesson_time'
                ),
                (sid,)
            ),
            payments=query(
                (
                    'SELECT v.subscription,v.total_price,v.paid_amount,v.debt FROM v_student_debts v JOIN '
                    'enrollments e ON e.id=v.enrollment_id WHERE e.student_id=%s'
                ),
                (sid,)
            ),
            pending_online=query(
                (
                    'SELECT p.id FROM payments p JOIN enrollments e ON e.id=p.enrollment_id WHERE '
                    "e.student_id=%s AND p.provider='yookassa' AND p.status='pending' AND "
                    'p.provider_payment_id IS NOT NULL'
                ),
                (sid,)
            ),
            materials=query(
                (
                    'SELECT DISTINCT m.title,m.category,m.description,m.id,m.file_url FROM materials m '
                    'JOIN lesson_materials lm ON lm.material_id=m.id JOIN lessons l ON l.id=lm.lesson_id '
                    'JOIN enrollments e ON e.id=l.enrollment_id WHERE e.student_id=%s AND e.status IN '
                    "('active','completed','expired') AND EXISTS (SELECT 1 FROM v_student_debts v WHERE "
                    'v.enrollment_id=e.id AND v.debt<=0)'
                ),
                (sid,)
            )
        )

    @bp.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('student.login'))

    @bp.post('/review')
    def review():
        content = request.form.get('content', '').strip()
        rating = request.form.get('rating', '')
        sid = session['student_id']
        if not 3 <= len(content) <= 2000 or rating not in ['1', '2', '3', '4', '5']:
            abort(400)
        rows = query(
            (
                'INSERT INTO reviews(author,content,student_id,rating,is_published) SELECT '
                'full_name,%s,id,%s,false FROM students WHERE id=%s ON CONFLICT(author) DO NOTHING '
                'RETURNING id'
            ),
            (content, int(rating), sid)
        )
        flash('Отзыв отправлен на модерацию.' if rows else 'Отзыв с таким именем уже существует. Обратись к преподавателю.')
        return redirect(url_for('student.dashboard') + '#review')

    @bp.post('/purchase')
    def purchase():
        method = request.form.get('method')
        if method not in ('yookassa', 'cash'):
            abort(400)
        plan = request.form.get('plan', '')
        if not plan.isdecimal():
            abort(400)
        if method == 'yookassa' and (not os.getenv('YOOKASSA_SHOP_ID') or not os.getenv('YOOKASSA_SECRET_KEY', '').startswith('test_')):
            flash('Тестовая оплата картой пока не настроена. Обратись к преподавателю.')
            return redirect(url_for('student.dashboard'))
        rows = query(
            (
                'WITH chosen AS (SELECT id,price FROM subscriptions WHERE id=%s), enrolled AS (INSERT '
                "INTO enrollments(student_id,subscription_id,status) SELECT %s,id,'pending' FROM "
                'chosen RETURNING id,subscription_id) INSERT INTO '
                'payments(enrollment_id,amount,method,status,paid_at,provider) SELECT '
                "e.id,c.price,%s,'pending',NULL,%s FROM enrolled e JOIN chosen c ON "
                'c.id=e.subscription_id RETURNING id,amount'
            ),
            (plan, session['student_id'], 'card' if method == 'yookassa' else method, method)
        )
        if not rows:
            flash('Абонемент не найден.')
            return redirect(url_for('student.dashboard'))
        pid, amount = rows[0]
        if method == 'yookassa':
            try:
                return_path = url_for('student.payment_return', pid=pid)
                return_base = os.getenv('YOOKASSA_RETURN_URL', '').strip()
                return_url = (
                    urljoin(return_base, return_path)
                    if return_base else url_for('student.payment_return', pid=pid, _external=True)
                )
                r = api(
                    'POST',
                    'payments',
                    headers={'Idempotence-Key': str(uuid.uuid4())},
                    json={
                        'amount': {'value': f'{amount:.2f}', 'currency': 'RUB'},
                        'capture': True,
                        'confirmation': {
                            'type': 'redirect',
                            'return_url': return_url
                        },
                        'description': 'Учебный абонемент',
                        'metadata': {'local_payment_id': str(pid)}
                    }
                )
                r.raise_for_status()
                data = r.json()
                query('UPDATE payments SET provider_payment_id=%s WHERE id=%s', (data['id'], pid))
                return redirect(data['confirmation']['confirmation_url'])
            except (requests.RequestException, KeyError, ValueError) as exc:
                from flask import current_app
                code = getattr(getattr(exc, 'response', None), 'status_code', None)
                current_app.logger.warning('YooKassa create payment %s: %s HTTP %s', pid, type(exc).__name__, code)
                if code in (401, 403):
                    flash('ЮKassa отклонила авторизацию. Проверь настройки тестового магазина.')
                elif code == 400:
                    flash('ЮKassa отклонила параметры платежа. Обратись к преподавателю.')
                else:
                    flash((
                        'Не удалось получить подтверждение создания платежа. Не повторяй оплату, пока не '
                        'проверишь её статус в ЮKassa.'
                    ))
        else:
            flash('Абонемент оформлен. Оплата ожидает подтверждения преподавателя.')
        return redirect(url_for('student.dashboard'))

    @bp.get('/payment/<int:pid>')
    def payment_return(pid):
        rows = query(
            (
                'SELECT p.provider_payment_id,p.amount FROM payments p JOIN enrollments e ON '
                "e.id=p.enrollment_id WHERE p.id=%s AND e.student_id=%s AND p.provider='yookassa'"
            ),
            (pid, session['student_id'])
        )
        if not rows:
            abort(404)
        remote, amount = rows[0]
        try:
            if not remote:
                raise ValueError()
            r = api('GET', 'payments/' + remote)
            r.raise_for_status()
            d = r.json()
            if d['id'] == remote and d['status'] == 'succeeded' and (d['paid'] is True) and (d['test'] is True) and (d['amount']['currency'] == 'RUB') and (Decimal(d['amount']['value']) == amount) and (d['metadata']['local_payment_id'] == str(pid)):
                query(
                    (
                        "WITH p AS (UPDATE payments SET status='paid',paid_at=COALESCE(paid_at,now()) WHERE "
                        "id=%s AND status='pending' RETURNING enrollment_id) UPDATE enrollments SET "
                        "status='active' WHERE id IN (SELECT enrollment_id FROM p) AND status='pending'"
                    ),
                    (pid,)
                )
                flash('Тестовая оплата подтверждена.')
            elif d.get('status') == 'canceled' and d.get('id') == remote:
                query(
                    (
                        "WITH p AS (UPDATE payments SET status='cancelled' WHERE id=%s AND status='pending' "
                        "RETURNING enrollment_id) UPDATE enrollments SET status='cancelled' WHERE id IN "
                        "(SELECT enrollment_id FROM p) AND status='pending'"
                    ),
                    (pid,)
                )
                flash('Платёж отменён. Деньги не списаны.')
            else:
                flash('Оплата пока не подтверждена.')
        except (requests.RequestException, KeyError, ValueError):
            flash('Не удалось проверить оплату. Повтори проверку позже.')
        return redirect(url_for('student.dashboard'))

    @bp.get('/material/<int:mid>')
    def download(mid):
        rows = query(
            (
                'SELECT m.file_url FROM materials m JOIN lesson_materials lm ON lm.material_id=m.id '
                'JOIN lessons l ON l.id=lm.lesson_id JOIN enrollments e ON e.id=l.enrollment_id WHERE '
                "m.id=%s AND e.student_id=%s AND e.status IN ('active','completed','expired') AND "
                'EXISTS (SELECT 1 FROM v_student_debts v WHERE v.enrollment_id=e.id AND v.debt<=0)'
            ),
            (mid, session['student_id'])
        )
        if not rows or not rows[0][0].startswith('private:'):
            abort(404)
        filename = rows[0][0][8:]
        if filename != secure_filename(filename):
            abort(404)
        return send_from_directory(Path(__file__).parent / 'private_materials', filename, as_attachment=True)
    return bp
