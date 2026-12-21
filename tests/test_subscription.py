import os
import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

import app
from student import create_student
from flask import Flask


class SubscriptionTests(unittest.TestCase):
    def setUp(self):
        app.app.config.update(TESTING=True)
        self.client = app.app.test_client()
        self.writes = []

    def db(self, sql, params=()):
        if sql.startswith('SELECT id,name'):
            return [(1, 'Вокал'), (2, 'Фортепиано')]
        if sql.startswith('SELECT id,title,direction_id'):
            return [(3, 'Вокал базовый', 1, 8000), (4, 'Фортепиано базовый', 2, 8000)]
        if sql.startswith('INSERT INTO applications'):
            self.writes.append(params)
            return None
        raise AssertionError(sql)

    def form(self):
        page = self.client.get('/contacts?direction_id=1&subscription_id=3')
        self.assertIn('name="subscription_id" value="3"', page.get_data(as_text=True))
        self.assertIn('data-hint="Вокал базовый"', page.get_data(as_text=True))
        with self.client.session_transaction() as session:
            token = session['token']
        return dict(name='Тест', contact='test@example.invalid',
                    direction_id='1', subscription_id='3', kind='regular', token=token)

    def test_selected_subscription_is_saved_and_emailed(self):
        with patch.object(app, 'query', side_effect=self.db), patch.object(app, 'send_email', return_value=True) as mail:
            result = self.client.post('/contacts', data=self.form())
            self.assertEqual(result.status_code, 302)
            self.assertEqual(self.writes[0][3], 3)
            self.assertIn('Вокал базовый', mail.call_args.args[0])

    def test_invalid_fields_preserve_selection(self):
        with patch.object(app, 'query', side_effect=self.db):
            fields = self.form()
            fields['contact'] = 'x'
            result = self.client.post('/contacts', data=fields)
            self.assertEqual(result.status_code, 400)
            self.assertIn('name="subscription_id" value="3"', result.get_data(as_text=True))
            self.assertEqual(self.writes, [])

    def test_mismatched_selection_rejected_and_can_be_corrected(self):
        with patch.object(app, 'query', side_effect=self.db):
            fields = self.form()
            fields['direction_id'] = '2'
            result = self.client.post('/contacts', data=fields)
            self.assertEqual(result.status_code, 400)
            self.assertNotIn('name="subscription_id"', result.get_data(as_text=True))
            self.assertEqual(self.writes, [])

    def test_single_lesson_clears_selected_plan(self):
        with patch.object(app, 'query', side_effect=self.db), patch.object(app, 'send_email', return_value=True):
            fields = self.form()
            fields['kind'] = 'single'
            result = self.client.post('/contacts', data=fields)
            self.assertEqual(result.status_code, 302)
            self.assertIsNone(self.writes[0][3])
            self.assertEqual(self.writes[0][4], 'Разовое занятие')


class PaymentTests(unittest.TestCase):
    def client(self, query):
        payment_app = Flask(__name__)
        payment_app.config.update(TESTING=True, SECRET_KEY='test-secret')
        payment_app.register_blueprint(create_student(query))
        client = payment_app.test_client()
        with client.session_transaction() as session:
            session['student_id'] = 1
            session['student_csrf'] = 'test'
        return client

    def test_unconfigured_payment_does_not_create_enrollment(self):
        query = Mock()
        client = self.client(query)
        with patch.dict(os.environ, {'YOOKASSA_SHOP_ID': '', 'YOOKASSA_SECRET_KEY': ''}):
            response = client.post('/student/purchase', data=dict(method='yookassa', plan='1', csrf='test'))
        self.assertEqual(response.status_code, 302)
        query.assert_not_called()

    def test_return_url_for_configured_base(self):
        query = Mock(side_effect=[[(5, Decimal('8000'))], None])
        client = self.client(query)
        response = Mock()
        response.json.return_value = {'id': 'test-remote', 'confirmation': {'confirmation_url': 'https://example.invalid/pay'}}
        with patch.dict(os.environ, {'YOOKASSA_SHOP_ID': 'test-shop', 'YOOKASSA_SECRET_KEY': 'test_key', 'YOOKASSA_RETURN_URL': 'http://localhost:5001'}), patch('student.requests.request', return_value=response) as request:
            result = client.post('/student/purchase', data=dict(method='yookassa', plan='1', csrf='test'))
        self.assertEqual(result.status_code, 302)
        self.assertEqual(request.call_args.kwargs['json']['confirmation']['return_url'], 'http://localhost:5001/student/payment/5')


if __name__ == '__main__':
    unittest.main()
