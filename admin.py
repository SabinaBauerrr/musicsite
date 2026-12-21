import os
import secrets
import hmac
from decimal import Decimal
from datetime import datetime, date, time
from pathlib import Path
from flask import flash
import psycopg2
from flask import Blueprint, render_template, request, session, redirect, url_for, abort

def create_admin(query):
    bp = Blueprint('admin', __name__, url_prefix='/admin')
    sections = {
        'applications': (
            'Заявки',
            (
                'SELECT a.id,a.name,a.contact,d.name,a.status,a.created_at,COALESCE(s.title,a.comment) FROM '
                'applications a JOIN directions d ON d.id=a.direction_id '
                'LEFT JOIN subscriptions s ON s.id=a.subscription_id ORDER BY a.id DESC'
            ),
            ['№', 'Имя', 'Контакт', 'Направление', 'Статус', 'Дата', 'Вид записи']
        ),
        'students': (
            'Ученики',
            'SELECT id,full_name,phone,email,created_at FROM students ORDER BY id',
            ['№', 'Имя', 'Телефон', 'Электронная почта', 'Дата регистрации']
        ),
        'subscriptions': (
            'Абонементы',
            (
                'SELECT st.full_name,s.title,s.price,s.lessons_count,get_remaining_lessons(e.id),CASE '
                "WHEN e.status='active' AND EXISTS (SELECT 1 FROM v_student_debts v WHERE "
                "v.enrollment_id=e.id AND v.debt>0) THEN 'pending' ELSE e.status END,e.purchase_date "
                'FROM enrollments e JOIN students st ON st.id=e.student_id JOIN subscriptions s ON '
                's.id=e.subscription_id ORDER BY e.id'
            ),
            ['Ученик', 'Абонемент', 'Цена', 'Всего занятий', 'Осталось', 'Статус', 'Дата покупки']
        ),
        'lessons': (
            'Расписание',
            (
                'SELECT student,direction,lesson_date,lesson_time,format,status FROM '
                'v_lesson_schedule ORDER BY lesson_date,lesson_time'
            ),
            ['Ученик', 'Направление', 'Дата', 'Время', 'Формат', 'Статус']
        ),
        'payments': (
            'Оплаты',
            (
                'SELECT v.student,v.subscription,v.total_price,v.paid_amount,v.debt,COALESCE((SELECT '
                "string_agg(DISTINCT p.provider, ', ') FROM payments p WHERE "
                "p.enrollment_id=v.enrollment_id),'—'),e.purchase_date,CASE WHEN v.debt<=0 THEN "
                "'paid' ELSE 'pending' END FROM v_student_debts v JOIN enrollments e ON "
                'e.id=v.enrollment_id ORDER BY v.enrollment_id'
            ),
            ['Ученик', 'Абонемент', 'Стоимость', 'Оплачено', 'Долг', 'Режим', 'Дата покупки', 'Статус']
        ),
        'materials': (
            'Материалы',
            (
                'SELECT m.title,m.category,m.description,l.lesson_date,st.full_name FROM materials m '
                'LEFT JOIN lesson_materials lm ON lm.material_id=m.id LEFT JOIN lessons l ON '
                'l.id=lm.lesson_id LEFT JOIN enrollments e ON e.id=l.enrollment_id LEFT JOIN students '
                'st ON st.id=e.student_id ORDER BY m.id,l.lesson_date'
            ),
            ['Материал', 'Категория', 'Описание', 'Дата занятия', 'Ученик']
        ),
        'reviews': (
            'Отзывы',
            'SELECT id,author,content,rating,is_published,created_at FROM reviews ORDER BY id',
            ['№', 'Автор', 'Текст', 'Оценка', 'Опубликован', 'Дата']
        )
    }
    labels = {
        'active': 'Активен',
        'pending': 'Ожидает оплаты',
        'completed': 'Завершён',
        'expired': 'Истёк',
        'cancelled': 'Отменён',
        'scheduled': 'Запланировано',
        'offline': 'Очно',
        'online': 'Онлайн',
        'paid': 'Оплачено',
        'new': 'Новая',
        'contacted': 'Связались',
        'closed': 'Закрыта',
        'notes': 'Ноты',
        'exercise': 'Упражнения',
        'audio': 'Аудио',
        'video': 'Видео',
        'cash': 'Наличные',
        'card': 'Карта',
        'transfer': 'Перевод',
        'demo': 'Демонстрационная оплата',
        'yookassa': 'Банковская карта'
    }

    @bp.app_template_filter('admin_value')
    def admin_value(v):
        if v is None:
            return '—'
        if isinstance(v, bool):
            return 'Да' if v else 'Нет'
        if isinstance(v, Decimal):
            return format(v, ',.2f').rstrip('0').rstrip('.').replace(',', ' ').replace('.', ',')
        if isinstance(v, datetime):
            return v.strftime('%d.%m.%Y %H:%M')
        if isinstance(v, date):
            return v.strftime('%d.%m.%Y')
        if isinstance(v, time):
            return v.strftime('%H:%M')
        if isinstance(v, str):
            return labels.get(v, v.replace(' — ', ' ') if v.startswith(('Вокал', 'Фортепиано')) else v)
        return v

    @bp.before_request
    def protect():
        if request.endpoint != 'admin.login' and (not session.get('teacher_authenticated')):
            return redirect(url_for('admin.login'))
        if request.method == 'POST' and (not hmac.compare_digest(request.form.get('csrf', ''), session.get('admin_csrf', '!'))):
            abort(400)

    @bp.route('/login', methods=['GET', 'POST'])
    def login():
        error = None
        if request.method == 'POST':
            password = os.getenv('ADMIN_PASSWORD', '')
            if password and hmac.compare_digest(request.form.get('password', '').encode(), password.encode()):
                session.clear()
                session['teacher_authenticated'] = True
                session['admin_csrf'] = secrets.token_urlsafe(32)
                return redirect(url_for('admin.dashboard'))
            error = 'Неверный пароль или пароль не настроен.'
        session.setdefault('admin_csrf', secrets.token_urlsafe(32))
        return render_template('admin.html', login=True, error=error)

    @bp.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('admin.login'))

    @bp.get('/')
    def dashboard():
        stats = query((
            'SELECT (SELECT count(*) FROM applications),(SELECT count(*) FROM students),(SELECT '
            "count(*) FROM enrollments WHERE status='active'),(SELECT "
            'coalesce(sum(greatest(debt,0)),0) FROM v_student_debts)'
        ))[0]
        return render_template(
            'admin.html',
            sections=sections,
            title='Обзор',
            stats=zip(['Заявки', 'Ученики', 'Активные абонементы', 'Задолженность, ₽'], stats),
            headers=sections['lessons'][2],
            rows=query((
                'SELECT student,direction,lesson_date,lesson_time,format,status FROM '
                "v_lesson_schedule WHERE status='scheduled' AND lesson_date>=CURRENT_DATE ORDER BY "
                'lesson_date,lesson_time LIMIT 10'
            ))
        )

    @bp.get('/<section>')
    def section(section):
        if section not in sections:
            abort(404)
        title, sql, headers = sections[section]
        if section == 'students':
            sql = 'SELECT id,full_name,phone,email,created_at FROM students ORDER BY lower(COALESCE(last_name,full_name)) ' + ('DESC' if request.args.get('sort') == 'desc' else 'ASC') + ',id'
        edit_rows = query(
            'SELECT id,full_name,phone,email,first_name,last_name FROM students WHERE id=%s',
            (request.args.get('edit', type=int),)
        ) if section == 'students' and request.args.get('edit', type=int) else []
        return render_template(
            'admin.html',
            sections=sections,
            title=title,
            headers=headers,
            rows=query(sql),
            section=section,
            edit=edit_rows[0] if edit_rows else None,
            choices=query((
                'SELECT e.id,st.full_name,s.title FROM enrollments e JOIN students st ON '
                'st.id=e.student_id JOIN subscriptions s ON s.id=e.subscription_id ORDER BY e.id'
            )),
            lesson_choices=query('SELECT lesson_id,student,lesson_date,lesson_time FROM v_lesson_schedule ORDER BY lesson_date'),
            pending=query((
                'SELECT p.id,st.full_name,p.amount FROM payments p JOIN enrollments e ON '
                "e.id=p.enrollment_id JOIN students st ON st.id=e.student_id WHERE p.status='pending' "
                "AND p.method='cash' AND p.provider IS DISTINCT FROM 'yookassa'"
            )),
            students=query((
                "SELECT id, COALESCE(NULLIF(TRIM(CONCAT_WS(' ', last_name, first_name)), ''), "
                "full_name) FROM students ORDER BY lower(COALESCE(NULLIF(last_name, ''), full_name)), "
                'id'
            )),
            catalog=query('SELECT id,title FROM subscriptions ORDER BY id')
        )

    @bp.post('/manage/<action>')
    def manage(action):
        f = request.form
        target = {
            'lesson': 'lessons',
            'lesson_status': 'lessons',
            'upload': 'materials',
            'payment': 'payments',
            'application': 'applications',
            'review': 'reviews',
            'student': 'students',
            'delete_student': 'students',
            'enroll': 'subscriptions',
            'price': 'subscriptions'
        }.get(action)
        if not target:
            abort(404)
        saved = None
        try:
            if action == 'lesson':
                result = query(
                    (
                        'INSERT INTO lessons(enrollment_id,lesson_date,lesson_time,format) SELECT id,%s,%s,%s '
                        "FROM enrollments WHERE student_id=%s AND status='active' AND "
                        'get_remaining_lessons(id)>(SELECT count(*) FROM lessons WHERE '
                        "enrollment_id=enrollments.id AND status='scheduled') AND EXISTS (SELECT 1 FROM "
                        'v_student_debts WHERE enrollment_id=enrollments.id AND debt<=0) ORDER BY '
                        'purchase_date,id LIMIT 1 RETURNING id'
                    ),
                    (f['date'], f['time'], f['format'], f['student'])
                )
                if not result:
                    flash('Нет оплаченного абонемента со свободными занятиями.')
                    return redirect(url_for('admin.section', section=target))
            elif action == 'lesson_status':
                query(
                    "UPDATE lessons SET status=%s,lesson_date=%s,lesson_time=%s WHERE id=%s AND status<>'completed'",
                    (f['status'], f['date'], f['time'], f['id'])
                )
            elif action == 'payment':
                query(
                    (
                        "WITH p AS (UPDATE payments SET status='paid',paid_at=now() WHERE id=%s AND "
                        "status='pending' AND method='cash' AND provider IS DISTINCT FROM 'yookassa' "
                        "RETURNING enrollment_id,amount) UPDATE enrollments e SET status='active' FROM p JOIN "
                        'subscriptions s ON true WHERE e.id=p.enrollment_id AND s.id=e.subscription_id AND '
                        "e.status='pending' AND (SELECT COALESCE(sum(amount),0) FROM payments WHERE "
                        "enrollment_id=e.id AND status='paid')+p.amount>=s.price"
                    ),
                    (f['id'],)
                )
            elif action == 'application':
                query('UPDATE applications SET status=%s WHERE id=%s', (f['status'], f['id']))
            elif action == 'review':
                query('UPDATE reviews SET is_published=%s WHERE id=%s', (f['published'] == 'yes', f['id']))
            elif action == 'student':
                query(
                    'UPDATE students SET full_name=%s,phone=%s,email=%s,first_name=%s,last_name=%s WHERE id=%s',
                    (
                        f['last_name'] + ' ' + f['first_name'],
                        f.get('phone') or None,
                        f['email'].strip().lower(),
                        f['first_name'],
                        f['last_name'],
                        f['id']
                    )
                )
            elif action == 'delete_student':
                deleted = query(
                    (
                        'DELETE FROM students WHERE id=%s AND NOT EXISTS (SELECT 1 FROM enrollments WHERE '
                        'student_id=students.id) RETURNING id'
                    ),
                    (f['id'],)
                )
                if not deleted:
                    flash('Нельзя удалить ученика с историей абонементов и оплат.')
                    return redirect(url_for('admin.section', section=target))
            elif action == 'enroll':
                query(
                    (
                        'WITH e AS (INSERT INTO enrollments(student_id,subscription_id,status) VALUES '
                        "(%s,%s,'pending') RETURNING id,subscription_id) INSERT INTO "
                        'payments(enrollment_id,amount,method,status,provider) SELECT '
                        "e.id,s.price,'cash','pending','cash' FROM e JOIN subscriptions s ON "
                        's.id=e.subscription_id'
                    ),
                    (f['student'], f['plan'])
                )
            elif action == 'price':
                query('UPDATE subscriptions SET price=%s WHERE id=%s', (f['price'], f['plan']))
            elif action == 'upload':
                ids = list(set((int(x) for x in f.getlist('lesson'))))
                if not ids:
                    raise ValueError('lessons')
                file = request.files['file']
                ext = Path(file.filename or '').suffix.lower()
                if ext not in ('.pdf', '.mp3', '.mp4', '.jpg', '.jpeg', '.png', '.wav'):
                    raise ValueError('format')
                folder = Path(__file__).parent / 'private_materials'
                folder.mkdir(exist_ok=True)
                saved = folder / (secrets.token_hex(16) + ext)
                file.save(saved)
                query(
                    (
                        'WITH m AS (INSERT INTO materials(title,file_url,category,description) VALUES '
                        '(%s,%s,%s,%s) RETURNING id) INSERT INTO lesson_materials(lesson_id,material_id) '
                        'SELECT unnest(%s::integer[]),id FROM m'
                    ),
                    (f['title'], 'private:' + saved.name, f['category'], f.get('description'), ids)
                )
            flash('Запрос обработан. Проверь обновлённые данные.')
        except (psycopg2.Error, ValueError, OSError, KeyError):
            if saved:
                saved.unlink(missing_ok=True)
            flash('Не удалось сохранить. Проверь данные и формат файла.')
        return redirect(url_for('admin.section', section=target))
    return bp
