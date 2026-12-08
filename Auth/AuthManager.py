import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
import streamlit as st


class AuthManager:
    def __init__(
        self,
        AccountsFile: str = "Auth/Accounts.json",
        SessionsFile: str = "Auth/Sessions.json",
    ):
        self.AccountsPath = Path(AccountsFile)
        self.SessionsPath = Path(SessionsFile)

    def LoadAccounts(self) -> dict:
        if "Accounts" in st.secrets:
            AccountsFromSecrets = {}
            for KeyName, RecordValue in st.secrets["Accounts"].items():
                AccountsFromSecrets[KeyName] = dict(RecordValue)
            return AccountsFromSecrets

        if not self.AccountsPath.exists():
            return {}
        with self.AccountsPath.open("r", encoding="utf-8") as FileHandle:
            Data = json.load(FileHandle)
        return Data if isinstance(Data, dict) else {}

    def GetAllUsers(self) -> list[dict]:
        AccountsData = self.LoadAccounts()
        UsersList = []
        for KeyName, RecordValue in AccountsData.items():
            if not isinstance(RecordValue, dict):
                continue
            StoredUser = str(RecordValue.get("Username", KeyName))
            UsersList.append(
                {
                    "Username": StoredUser,
                    "Nickname": str(RecordValue.get("Nickname", StoredUser)),
                }
            )
        return UsersList

    def GetOtherUsers(self, CurrentUsername: str) -> list[dict]:
        return [
            User
            for User in self.GetAllUsers()
            if User["Username"] != CurrentUsername
        ]

    def _LoadSessions(self) -> dict:
        if not self.SessionsPath.exists():
            return {}
        with self.SessionsPath.open("r", encoding="utf-8") as FileHandle:
            Data = json.load(FileHandle)
        return Data if isinstance(Data, dict) else {}

    def _SaveSessions(self, SessionsData: dict) -> None:
        self.SessionsPath.parent.mkdir(parents=True, exist_ok=True)
        TempPath = self.SessionsPath.with_suffix(".tmp")
        with TempPath.open("w", encoding="utf-8") as FileHandle:
            json.dump(SessionsData, FileHandle, indent=2, ensure_ascii=False)
        os.replace(TempPath, self.SessionsPath)

    def GetUserByUsername(self, UserName: str) -> dict | None:
        for User in self.GetAllUsers():
            if User["Username"] == UserName:
                return User
        return None

    def AuthenticateUser(self, UserName: str, PlainPassword: str) -> tuple[bool, dict | None]:
        CleanUser = UserName.strip()
        if not CleanUser or not PlainPassword:
            return False, None

        AccountsData = self.LoadAccounts()
        UserRecord = None

        for KeyName, RecordValue in AccountsData.items():
            if not isinstance(RecordValue, dict):
                continue
            StoredUser = str(RecordValue.get("Username", KeyName))
            if StoredUser == CleanUser:
                UserRecord = RecordValue
                break

        if not UserRecord:
            return False, None

        StoredPassword = str(UserRecord.get("Password", ""))
        if not hmac.compare_digest(PlainPassword, StoredPassword):
            return False, None

        return True, {
            "Username": str(UserRecord.get("Username", CleanUser)),
            "Nickname": str(UserRecord.get("Nickname", CleanUser)),
        }

    def CreateSessionToken(self, UserName: str, DaysValid: int = 30) -> str:
        Token = secrets.token_urlsafe(32)
        ExpiresAt = (datetime.now(timezone.utc) + timedelta(days=DaysValid)).isoformat()
        SessionsData = self._LoadSessions()
        SessionsData[Token] = {
            "Username": UserName,
            "ExpiresAt": ExpiresAt,
        }
        self._SaveSessions(SessionsData)
        return Token

    def ValidateSessionToken(self, Token: str | None) -> dict | None:
        if not Token:
            return None

        SessionsData = self._LoadSessions()
        SessionInfo = SessionsData.get(Token)
        if not SessionInfo:
            return None

        ExpiresAt = datetime.fromisoformat(SessionInfo["ExpiresAt"])
        if datetime.now(timezone.utc) > ExpiresAt:
            self.RevokeSessionToken(Token)
            return None

        return self.GetUserByUsername(SessionInfo["Username"])

    def RevokeSessionToken(self, Token: str | None) -> None:
        if not Token:
            return
        SessionsData = self._LoadSessions()
        if Token in SessionsData:
            del SessionsData[Token]
            self._SaveSessions(SessionsData)
