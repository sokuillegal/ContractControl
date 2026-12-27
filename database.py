
import sqlite3
from pathlib import Path
from datetime import date

DATABASE_PATH = Path(__file__).parent / "contract_control.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS counterparties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                inn TEXT,
                contact_person TEXT,
                phone TEXT,
                email TEXT,
                address TEXT
            );

            CREATE TABLE IF NOT EXISTS contracts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contract_number TEXT NOT NULL,
                title TEXT NOT NULL,
                counterparty_id INTEGER NOT NULL,
                responsible_user_id INTEGER,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                amount REAL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Действует',
                description TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (counterparty_id) REFERENCES counterparties(id),
                FOREIGN KEY (responsible_user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS obligations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contract_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Не выполнено',
                completed_at TEXT,
                FOREIGN KEY (contract_id) REFERENCES contracts(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS change_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                contract_id INTEGER,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (contract_id) REFERENCES contracts(id)
            );
            """
        )


if __name__ == "__main__":
    init_db()
    print("База данных успешно создана.")

def get_all_counterparties():
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM counterparties ORDER BY name"
        ).fetchall()


def add_counterparty(name, inn, contact_person, phone, email, address):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO counterparties
                (name, inn, contact_person, phone, email, address)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, inn, contact_person, phone, email, address),
        )

def get_all_contracts():
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT contracts.*,
                   counterparties.name AS counterparty_name
            FROM contracts
            JOIN counterparties
                ON contracts.counterparty_id = counterparties.id
            ORDER BY contracts.created_at DESC
            """
        ).fetchall()


def add_contract(
    contract_number,
    title,
    counterparty_id,
    start_date,
    end_date,
    amount,
    status,
    description,
):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO contracts (
                contract_number,
                title,
                counterparty_id,
                start_date,
                end_date,
                amount,
                status,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contract_number,
                title,
                counterparty_id,
                start_date,
                end_date,
                amount,
                status,
                description,
            ),
        )

def get_all_obligations():
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT obligations.*,
                   contracts.contract_number,
                   contracts.title AS contract_title
            FROM obligations
            JOIN contracts
                ON obligations.contract_id = contracts.id
            ORDER BY obligations.due_date
            """
        ).fetchall()


def add_obligation(contract_id, title, description, due_date):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO obligations (
                contract_id,
                title,
                description,
                due_date
            )
            VALUES (?, ?, ?, ?)
            """,
            (contract_id, title, description, due_date),
        )


def update_obligation_status(obligation_id, status):
    completed_at = (
        date.today().isoformat()
        if status == "Выполнено"
        else None
    )

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE obligations
            SET status = ?, completed_at = ?
            WHERE id = ?
            """,
            (status, completed_at, obligation_id),
        )
