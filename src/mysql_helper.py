#mysql_helper.py
import mysql.connector
from mysql.connector import Error
from typing import Optional, Dict, List
import hashlib, secrets
from .config import Config


class MySQLHelper:
    """Minimal MySQL helper to track assessment completion by anonymous user token."""

    def __init__(self):
        self._ensure_schema()

    def _get_conn(self):
        return mysql.connector.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB,
        )

    def _ensure_schema(self):
        try:
            conn = self._get_conn()
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_tokens (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    token VARCHAR(128) NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS assessment_status (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_token_id INT NOT NULL,
                    is_completed TINYINT(1) NOT NULL DEFAULT 0,
                    completed_at TIMESTAMP NULL,
                    FOREIGN KEY (user_token_id) REFERENCES user_tokens(id) ON DELETE CASCADE,
                    UNIQUE KEY uniq_user_token (user_token_id)
                ) ENGINE=InnoDB
                """
            )
            # Users and sessions
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    first_name VARCHAR(100) NULL,
                    last_name VARCHAR(100) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    session_token VARCHAR(255) NOT NULL UNIQUE,
                    expires_at TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            # Store per-question answers
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_assessment_responses (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    question_id VARCHAR(64) NOT NULL,
                    answer TEXT NOT NULL,
                    answered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uniq_user_q (user_id, question_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_assessment_completion (
                    user_id INT PRIMARY KEY,
                    is_completed TINYINT(1) NOT NULL DEFAULT 0,
                    completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            conn.commit()
        finally:
            try:
                cur.close()
                conn.close()
            except Exception:
                pass

    def ensure_user_token(self, token: str) -> int:
        """Ensure the token exists; return its user_tokens.id."""
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id FROM user_tokens WHERE token=%s", (token,))
            row = cur.fetchone()
            if row:
                return row[0]
            cur.execute("INSERT INTO user_tokens (token) VALUES (%s)", (token,))
            conn.commit()
            return cur.lastrowid
        finally:
            cur.close()
            conn.close()

    def is_assessment_completed(self, token: str) -> bool:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT s.is_completed
                FROM assessment_status s
                JOIN user_tokens u ON u.id = s.user_token_id
                WHERE u.token=%s
                """,
                (token,),
            )
            row = cur.fetchone()
            return bool(row[0]) if row else False
        finally:
            cur.close()
            conn.close()

    def mark_assessment_completed(self, token: str, user_id: Optional[int] = None):
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            user_token_id = self.ensure_user_token(token)
            cur.execute(
                """
                INSERT INTO assessment_status (user_token_id, is_completed, completed_at)
                VALUES (%s, 1, NOW())
                ON DUPLICATE KEY UPDATE is_completed=VALUES(is_completed), completed_at=VALUES(completed_at)
                """,
                (user_token_id,),
            )
            conn.commit()
            if user_id is not None:
                self._mark_user_completion(conn, user_id)
        finally:
            cur.close()
            conn.close()

    # ===== Auth helpers =====
    def _hash_password(self, password: str) -> str:
        salt = secrets.token_hex(16)
        return f"{salt}:{hashlib.sha256((password + salt).encode()).hexdigest()}"

    def _verify_password(self, password: str, stored: str) -> bool:
        try:
            salt, h = stored.split(":", 1)
            return hashlib.sha256((password + salt).encode()).hexdigest() == h
        except Exception:
            return False

    def create_user(self, email: str, password: str, first_name: Optional[str] = None, last_name: Optional[str] = None) -> int:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                raise ValueError("Email already registered")
            cur.execute(
                "INSERT INTO users (email, password_hash, first_name, last_name) VALUES (%s,%s,%s,%s)",
                (email, self._hash_password(password), first_name, last_name),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            cur.close(); conn.close()

    def authenticate_user(self, email: str, password: str) -> Optional[Dict]:
        conn = self._get_conn()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT id, email, password_hash, first_name, last_name FROM users WHERE email=%s", (email,))
            row = cur.fetchone()
            if row and self._verify_password(password, row["password_hash"]):
                return {k: row[k] for k in ["id","email","first_name","last_name"]}
            return None
        finally:
            cur.close(); conn.close()

    def create_session(self, user_id: int, hours: int = 24) -> str:
        token = secrets.token_urlsafe(32)
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute("INSERT INTO user_sessions (user_id, session_token, expires_at) VALUES (%s,%s, DATE_ADD(NOW(), INTERVAL %s HOUR))", (user_id, token, hours))
            conn.commit()
            return token
        finally:
            cur.close(); conn.close()

    def validate_session(self, token: str) -> Optional[Dict]:
        conn = self._get_conn()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT u.id, u.email, u.first_name, u.last_name
                FROM user_sessions s JOIN users u ON u.id=s.user_id
                WHERE s.session_token=%s AND (s.expires_at IS NULL OR s.expires_at>NOW())
                """,
                (token,),
            )
            return cur.fetchone()
        finally:
            cur.close(); conn.close()

    def save_answer(self, user_id: int, question_id: str, answer: str):
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO user_assessment_responses (user_id, question_id, answer)
                VALUES (%s,%s,%s)
                ON DUPLICATE KEY UPDATE answer=VALUES(answer), answered_at=NOW()
                """,
                (user_id, question_id, answer),
            )
            conn.commit()
        finally:
            cur.close(); conn.close()

    def get_user_assessment_responses(self, user_id: int) -> List[Dict[str, str]]:
        conn = self._get_conn()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT question_id, answer, answered_at
                FROM user_assessment_responses
                WHERE user_id=%s
                ORDER BY answered_at ASC, id ASC
                """,
                (user_id,),
            )
            return cur.fetchall()
        finally:
            cur.close(); conn.close()

    def get_user(self, user_id: int) -> Optional[Dict]:
        conn = self._get_conn()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT id, email, first_name, last_name, created_at FROM users WHERE id=%s",
                (user_id,),
            )
            return cur.fetchone()
        finally:
            cur.close(); conn.close()

    def get_dashboard_stats(self) -> Dict[str, int]:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM users")
            total_users = cur.fetchone()[0]

            cur.execute(
                """
                SELECT COUNT(*)
                FROM assessment_status
                WHERE is_completed = 1
                """
            )
            completed_assessments = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM user_assessment_responses")
            total_answers = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM user_sessions")
            total_sessions = cur.fetchone()[0]

            return {
                "total_users": total_users,
                "completed_assessments": completed_assessments,
                "total_answers": total_answers,
                "total_sessions": total_sessions,
            }
        finally:
            cur.close(); conn.close()

    def get_recent_users(self, limit: int = 5) -> List[Dict]:
        conn = self._get_conn()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT id, email, first_name, last_name, created_at
                FROM users
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            return cur.fetchall()
        finally:
            cur.close(); conn.close()

    def _mark_user_completion(self, conn, user_id: int):
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO user_assessment_completion (user_id, is_completed, completed_at)
            VALUES (%s, 1, NOW())
            ON DUPLICATE KEY UPDATE is_completed=VALUES(is_completed), completed_at=VALUES(completed_at)
            """,
            (user_id,),
        )
        conn.commit()
        cur.close()

    def mark_user_completion(self, user_id: int):
        conn = self._get_conn()
        try:
            self._mark_user_completion(conn, user_id)
        finally:
            conn.close()

    def is_user_assessment_completed(self, user_id: int) -> bool:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT is_completed
                FROM user_assessment_completion
                WHERE user_id=%s
                """,
                (user_id,),
            )
            row = cur.fetchone()
            return bool(row[0]) if row else False
        finally:
            cur.close(); conn.close()

