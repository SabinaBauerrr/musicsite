from getpass import getpass
from werkzeug.security import generate_password_hash
from app import query
email = input('Email ученика: ').strip()
p = getpass('Новый пароль (не менее 8 символов): ')
if len(p) < 8:
    raise SystemExit('Пароль слишком короткий')
if p != getpass('Повтори пароль: '):
    raise SystemExit('Пароли не совпадают')
rows = query(
    'UPDATE students SET password_hash=%s WHERE email=%s RETURNING id',
    (generate_password_hash(p), email)
)
print('Пароль установлен' if rows else 'Ученик не найден')
