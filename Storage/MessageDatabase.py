import os
import sqlite3
from datetime import datetime, timezone
from cryptography.fernet import Fernet


class MessageDatabase:
    def __init__(self, DbPath: str = "PaeseZap.db", SecretKey: str | None = None):
        self.DbPath = DbPath
        KeyToUse = SecretKey or os.environ.get("PAESEZAP_KEY")
        if not KeyToUse:
            raise ValueError("Chave de criptografia nao definida.")
        self.Cipher = Fernet(KeyToUse.encode("utf-8"))
        self._InitSchema()

    def _GetConnection(self) -> sqlite3.Connection:
        Conn = sqlite3.connect(self.DbPath, timeout=10.0)
        Conn.execute("PRAGMA journal_mode=WAL;")
        return Conn

    def _InitSchema(self) -> None:
        with self._GetConnection() as Conn:
            Conn.execute(
                """
                CREATE TABLE IF NOT EXISTS Messages (
                    Id INTEGER PRIMARY KEY AUTOINCREMENT,
                    SenderName TEXT NOT NULL,
                    EncryptedBody BLOB NOT NULL,
                    CreatedAt TEXT NOT NULL
                )
                """
            )
            Conn.commit()

    def AddMessage(self, SenderName: str, PlainText: str) -> None:
        EncryptedData = self.Cipher.encrypt(PlainText.encode("utf-8"))
        Timestamp = datetime.now(timezone.utc).isoformat()
        with self._GetConnection() as Conn:
            Conn.execute(
                """
                INSERT INTO Messages (SenderName, EncryptedBody, CreatedAt)
                VALUES (?, ?, ?)
                """,
                (SenderName, EncryptedData, Timestamp),
            )
            Conn.commit()

    def GetRecentMessages(self, Limit: int = 100) -> list[dict]:
        with self._GetConnection() as Conn:
            Cursor = Conn.execute(
                """
                SELECT Id, SenderName, EncryptedBody, CreatedAt
                FROM Messages
                ORDER BY Id DESC
                LIMIT ?
                """,
                (Limit,),
            )
            Rows = Cursor.fetchall()

        Messages = []
        for RowId, SenderName, EncryptedBody, CreatedAt in reversed(Rows):
            DecryptedText = self.Cipher.decrypt(EncryptedBody).decode("utf-8")
            Messages.append(
                {
                    "Id": RowId,
                    "SenderName": SenderName,
                    "Text": DecryptedText,
                    "CreatedAt": CreatedAt,
                }
            )
        return Messages

    def ClearMessages(self) -> None:
        with self._GetConnection() as Conn:
            Conn.execute("DELETE FROM Messages")
            Conn.commit()
