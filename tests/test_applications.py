import os
import unittest
from unittest.mock import Mock, patch

import psycopg2

import app
from email_notify import send_email


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        app.app.config.update(TESTING=True)
        self.client = app.app.test_client()
        self.writes = []

    def db(self, sql, params=()):
        if sql.startswith("SELECT id,name"):
            return [(1, "Вокал")]
        if sql.startswith("SELECT id,title,direction_id"):
            return [(1, "Вокал базовый", 1, 8000)]
        if sql.startswith("INSERT INTO applications"):
            self.writes.append(params)
            return None
        raise AssertionError(sql)

    def submit(self, token=None, **extra):
        if token is None:
            self.client.get("/contacts")
            with self.client.session_transaction() as session:
                token = session["token"]
        fields = dict(name="Тест", contact="test@example.invalid",
                      direction_id="1", kind="trial", token=token)
        fields.update(extra)
        return self.client.post("/contacts", data=fields), token

    def test_email_sent_after_database_save(self):
        def notify(message):
            self.assertEqual(len(self.writes), 1)
            self.assertIn("Пробный урок", message)
            return True

        with patch.object(app, "query", side_effect=self.db), patch.object(
            app, "send_email", side_effect=notify
        ) as mail:
            result, token = self.submit()
            self.assertEqual(result.status_code, 302)
            self.assertIn("Заявка сохранена!", self.client.get("/contacts").get_data(as_text=True))
            self.submit(token)
            self.assertEqual(len(self.writes), 1)
            mail.assert_called_once()

    def test_email_failure_does_not_lose_application(self):
        for side_effect, return_value in [(None, False), (OSError("SMTP offline"), None)]:
            with self.subTest(side_effect=side_effect):
                self.writes.clear()
                with patch.object(app, "query", side_effect=self.db), patch.object(
                    app, "send_email", side_effect=side_effect, return_value=return_value
                ):
                    result, _ = self.submit()
                    self.assertEqual(result.status_code, 302)
                    self.assertEqual(len(self.writes), 1)

    def test_database_failure_does_not_send_email(self):
        def failing_db(sql, params=()):
            if sql.startswith("INSERT INTO applications"):
                raise psycopg2.OperationalError("test DB unavailable")
            return self.db(sql, params)

        with patch.object(app, "query", side_effect=failing_db), patch.object(
            app, "send_email"
        ) as mail:
            result, _ = self.submit()
            self.assertEqual(result.status_code, 503)
            mail.assert_not_called()

    def test_invalid_fields_do_not_send_email(self):
        with patch.object(app, "query", side_effect=self.db), patch.object(
            app, "send_email"
        ) as mail:
            result, _ = self.submit(contact="x")
            self.assertEqual(result.status_code, 400)
            self.assertEqual(self.writes, [])
            mail.assert_not_called()


class SMTPTests(unittest.TestCase):
    def test_ssl_and_starttls(self):
        for mode in ("ssl", "starttls"):
            with self.subTest(mode=mode):
                server = Mock()
                server.__enter__ = Mock(return_value=server)
                server.__exit__ = Mock(return_value=None)
                settings = dict(SMTP_HOST="smtp.example.invalid", SMTP_PORT="",
                                SMTP_SECURITY=mode, SMTP_USER="from@example.invalid",
                                SMTP_PASSWORD="fake", SMTP_FROM="from@example.invalid",
                                SMTP_TO="to@example.invalid")
                with patch.dict(os.environ, settings), patch(
                    "email_notify.smtplib.SMTP_SSL", return_value=server
                ), patch("email_notify.smtplib.SMTP", return_value=server):
                    self.assertTrue(send_email("Проверка"))
                    server.send_message.assert_called_once()
                    self.assertEqual(server.starttls.called, mode == "starttls")
                    self.assertEqual(server.send_message.call_args.args[0].get_content().strip(), "Проверка")


if __name__ == "__main__":
    unittest.main()
