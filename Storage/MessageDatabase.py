import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from cryptography.fernet import Fernet


def BuildPairRoomKey(UserA: str, UserB: str) -> str:
    OrderedPair = sorted([UserA.strip(), UserB.strip()])
    return f"{OrderedPair[0]}::{OrderedPair[1]}"


class MessageDatabase:
    def __init__(self, DbPath: str = "PaeseZap.db", SecretKey: str | None = None):
        self.DbPath = DbPath
        Path(self.DbPath).parent.mkdir(parents=True, exist_ok=True)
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
                    RoomKey TEXT NOT NULL,
                    SenderName TEXT NOT NULL,
                    EncryptedBody BLOB NOT NULL,
                    CreatedAt TEXT NOT NULL
                )
                """
            )
            Columns = [
                Row[1]
                for Row in Conn.execute("PRAGMA table_info(Messages);").fetchall()
            ]
            if "RoomKey" not in Columns:
                Conn.execute(
                    "ALTER TABLE Messages ADD COLUMN RoomKey TEXT NOT NULL DEFAULT 'legacy::chat';"
                )
            Conn.execute(
                "CREATE INDEX IF NOT EXISTS IdxMessagesRoomKey ON Messages (RoomKey, Id);"
            )

            Conn.execute(
                """
                CREATE TABLE IF NOT EXISTS PushSubscriptions (
                    Id INTEGER PRIMARY KEY AUTOINCREMENT,
                    Username TEXT NOT NULL,
                    Endpoint TEXT NOT NULL UNIQUE,
                    SubscriptionJson TEXT NOT NULL,
                    UpdatedAt TEXT NOT NULL
                )
                """
            )
            Conn.execute(
                "CREATE INDEX IF NOT EXISTS IdxPushUser ON PushSubscriptions (Username);"
            )
            Conn.commit()

    def AddMessage(self, RoomKey: str, SenderName: str, PlainText: str) -> None:
        EncryptedData = self.Cipher.encrypt(PlainText.encode("utf-8"))
        Timestamp = datetime.now(timezone.utc).isoformat()
        with self._GetConnection() as Conn:
            Conn.execute(
                """
                INSERT INTO Messages (RoomKey, SenderName, EncryptedBody, CreatedAt)
                VALUES (?, ?, ?, ?)
                """,
                (RoomKey, SenderName, EncryptedData, Timestamp),
            )
            Conn.commit()

    def GetRecentMessages(self, RoomKey: str, Limit: int = 100) -> list[dict]:
        with self._GetConnection() as Conn:
            Cursor = Conn.execute(
                """
                SELECT Id, SenderName, EncryptedBody, CreatedAt
                FROM Messages
                WHERE RoomKey = ?
                ORDER BY Id DESC
                LIMIT ?
                """,
                (RoomKey, Limit),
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

    def SavePushSubscription(self, Username: str, SubscriptionDict: dict) -> None:
        Endpoint = str(SubscriptionDict.get("endpoint", "")).strip()
        if not Username.strip() or not Endpoint:
            return
        Serialized = json.dumps(SubscriptionDict, ensure_ascii=False)
        NowIso = datetime.now(timezone.utc).isoformat()
        with self._GetConnection() as Conn:
            Conn.execute(
                """
                INSERT INTO PushSubscriptions (Username, Endpoint, SubscriptionJson, UpdatedAt)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(Endpoint) DO UPDATE SET
                    Username = excluded.Username,
                    SubscriptionJson = excluded.SubscriptionJson,
                    UpdatedAt = excluded.UpdatedAt
                """,
                (Username.strip(), Endpoint, Serialized, NowIso),
            )
            Conn.commit()

    def GetPushSubscriptionsForUsers(self, Usernames: list[str]) -> list[dict]:
        CleanUsers = [U.strip() for U in Usernames if U and U.strip()]
        if not CleanUsers:
            return []
        Placeholders = ",".join("?" for _ in CleanUsers)
        with self._GetConnection() as Conn:
            Rows = Conn.execute(
                f"""
                SELECT Endpoint, SubscriptionJson
                FROM PushSubscriptions
                WHERE Username IN ({Placeholders})
                """,
                CleanUsers,
            ).fetchall()

        Results = []
        for Endpoint, RawJson in Rows:
            try:
                Results.append(
                    {
                        "Endpoint": Endpoint,
                        "Subscription": json.loads(RawJson),
                    }
                )
            except json.JSONDecodeError:
                continue
        return Results

    def RemovePushSubscription(self, Endpoint: str) -> None:
        with self._GetConnection() as Conn:
            Conn.execute("DELETE FROM PushSubscriptions WHERE Endpoint = ?", (Endpoint,))
            Conn.commit()

    def ClearRoomMessages(self, RoomKey: str) -> None:
        with self._GetConnection() as Conn:
            Conn.execute("DELETE FROM Messages WHERE RoomKey = ?", (RoomKey,))
            Conn.commit()

    def ClearMessages(self) -> None:
        with self._GetConnection() as Conn:
            Conn.execute("DELETE FROM Messages")
            Conn.commit()
