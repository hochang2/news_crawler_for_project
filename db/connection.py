"""
Database connection manager
"""
import psycopg2
import time
from contextlib import contextmanager
from config.database import DB_CONFIG


def get_connection():
    """DB 연결 생성"""
    max_retries = 5
    for i in range(max_retries):
        try:
            return psycopg2.connect(**DB_CONFIG)
        except psycopg2.OperationalError:
            if i < max_retries - 1:
                time.sleep(2)
            else:
                raise Exception("DB 연결 실패! Docker가 실행 중인지 확인하세요.")


def close_connection(conn):
    """DB 연결 종료"""
    if conn:
        conn.close()


@contextmanager
def db_session():
    """Context manager로 자동 연결/커밋/종료 처리"""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
