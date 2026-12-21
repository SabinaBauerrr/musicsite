import os
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, session
from dotenv import load_dotenv
import psycopg2
import secrets
from email_notify import send_email
load_dotenv(Path(__file__).with_name('.env'), override=False)
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
app.secret_key = os.getenv('SECRET_KEY') or secrets.token_hex(32)

def connect():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        dbname=os.getenv('DB_NAME', 'alina'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', ''),
        connect_timeout=3
    )

def query(sql, params=()):
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall() if cur.description else None
    finally:
        conn.close()

@app.get('/')
def home():
    try:
        reviews = query(
            (
                'SELECT author, content, image_path, rating, created_at FROM reviews WHERE '
                'is_published AND content IS NOT NULL AND btrim(content) <> %s ORDER BY id'
            ),
            ('',)
        )
        error = False
    except psycopg2.Error as exc:
        app.logger.error('PostgreSQL: %s', exc)
        reviews = []
        error = True
    return render_template('index.html', reviews=reviews, error=error)

@app.get('/program')
def program():
    return render_template(
        'program.html',
        plans=query((
            'SELECT s.id,s.title,d.name,s.direction_id,s.lessons_count,s.price,s.duration_days '
            'FROM subscriptions s JOIN directions d ON d.id=s.direction_id ORDER BY '
            'd.id,s.lessons_count'
        ))
    )

@app.route('/contacts', methods=['GET', 'POST'])
def contacts():
    values = request.form if request.method == 'POST' else request.args
    try:
        directions = query('SELECT id,name FROM directions ORDER BY id')
        plans = query('SELECT id,title,direction_id,price FROM subscriptions ORDER BY direction_id,lessons_count')
    except psycopg2.Error as exc:
        app.logger.error('PostgreSQL: %s', exc)
        return (
            render_template(
                'contacts.html',
                directions=[('vocal', 'Вокал'), ('piano', 'Фортепиано'), ('both', 'Оба направления')],
                values=values,
                db_unavailable=True,
                error='База данных недоступна. Отправка временно отключена.'
            ),
            503
        )
    direction = values.get('direction_id', '')
    plan = values.get('subscription_id', '')
    kind = values.get('kind', '')

    if plan in ('single', 'trial'):
        kind, plan = plan, ''
    elif kind in ('single', 'trial'):
        plan = ''
    elif plan:
        kind = 'regular'

    selected_plan = next(
        (item for item in plans if str(item[0]) == plan and str(item[2]) == direction),
        None
    )

    def render_form(error=None, status=200):
        return render_template(
            'contacts.html',
            directions=directions,
            values=values,
            selected_plan=selected_plan,
            error=error
        ), status

    if request.method == 'POST':
        name = values.get('name', '').strip()
        contact = values.get('contact', '').strip()
        token = values.get('token', '')

        if not token or token != session.get('token'):
            flash('Форма устарела или уже отправлена. Попробуй снова.', 'error')
            return redirect(url_for('contacts'))
        if kind not in ('single', 'trial', 'regular'):
            return render_form('Выбери формат записи.', 400)
        if plan and selected_plan is None:
            return render_form('Выбери абонемент соответствующего направления.', 400)
        if not (
            2 <= len(name) <= 100
            and 5 <= len(contact) <= 200
            and direction in [str(item[0]) for item in directions]
        ):
            return render_form('Проверь имя, направление и контактные данные.', 400)

        format_name = {
            'trial': 'Пробный урок',
            'single': 'Разовое занятие',
            'regular': 'Абонемент'
        }[kind]
        try:
            query(
                'INSERT INTO applications(name,contact,direction_id,subscription_id,comment) '
                'VALUES (%s,%s,%s,%s,%s)',
                (name, contact, int(direction), selected_plan[0] if selected_plan else None, format_name)
            )
        except psycopg2.Error as exc:
            app.logger.error('PostgreSQL: %s', exc)
            return render_form('Не удалось сохранить заявку. Попробуй снова.', 503)

        direction_name = next(item[1] for item in directions if str(item[0]) == direction)
        if selected_plan:
            format_name = selected_plan[1]
        session.pop('token', None)
        message = (
            f'Новая заявка на занятие\nИмя: {name}\nКонтакт: {contact}\n'
            f'Направление: {direction_name}\nФормат: {format_name}'
        )
        try:
            if not send_email(message):
                app.logger.warning('Email notification not sent; application saved')
        except Exception:
            app.logger.warning('Email notification failed; application saved')

        flash('Заявка сохранена! Скоро мы свяжемся с тобой.', 'success')
        return redirect(url_for('contacts') + '#application')

    session['token'] = secrets.token_urlsafe(24)
    return render_form()

from student import create_student
app.register_blueprint(create_student(query))
from admin import create_admin
app.register_blueprint(create_admin(query))
if __name__ == '__main__':
    app.run()
