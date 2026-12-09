import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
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

    def _GetSessionSigningKey(self) -> bytes:
        Secret = (
            st.secrets.get("SESSION_SECRET")
            or st.secrets.get("PAESEZAP_KEY")
            or ""
        )
        if not Secret:
            raise ValueError(
                "Chave de assinatura de sessão (SESSION_SECRET ou PAESEZAP_KEY) não configurada em st.secrets."
            )
        return str(Secret).encode("utf-8")

    def _GetSessionVersion(self) -> int:
        try:
            return int(st.secrets.get("SESSION_VERSION", 1))
        except (TypeError, ValueError):
            return 1

    def LoadAccounts(self) -> dict:
        if "Accounts" in st.secrets:
            AccountsFromSecrets = {}
            for KeyName, RecordValue in st.secrets["Accounts"].items():
                if isinstance(RecordValue, Mapping):
                    AccountsFromSecrets[str(KeyName)] = dict(RecordValue)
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
            if not isinstance(RecordValue, Mapping):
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

    def LoadGroups(self) -> dict:
        if "Groups" in st.secrets:
            GroupsFromSecrets = {}
            for GroupId, RecordValue in st.secrets["Groups"].items():
                if isinstance(RecordValue, Mapping):
                    GroupsFromSecrets[str(GroupId)] = dict(RecordValue)
            return GroupsFromSecrets

        GroupsPath = self.AccountsPath.parent / "Groups.json"
        if not GroupsPath.exists():
            return {}
        with GroupsPath.open("r", encoding="utf-8") as FileHandle:
            Data = json.load(FileHandle)
        return Data if isinstance(Data, dict) else {}

    def GetUserGroups(self, UserName: str) -> list[dict]:
        GroupsData = self.LoadGroups()
        UserGroups = []
        for GroupId, RecordValue in GroupsData.items():
            if not isinstance(RecordValue, Mapping):
                continue
            RawMembers = RecordValue.get("Members", [])
            if not isinstance(RawMembers, (list, tuple, set)):
                continue
            MembersList = [str(Member).strip() for Member in RawMembers]
            if UserName in MembersList:
                GroupName = str(RecordValue.get("Name", GroupId))
                CleanGroupId = str(GroupId).strip()
                UserGroups.append(
                    {
                        "GroupId": CleanGroupId,
                        "Name": GroupName,
                        "Members": MembersList,
                        "RoomKey": f"group::{CleanGroupId}",
                    }
                )
        return UserGroups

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
            if not isinstance(RecordValue, Mapping):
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
        ExpiresAt = (datetime.now(timezone.utc) + timedelta(days=DaysValid)).isoformat()
        Payload = {
            "Username": UserName.strip(),
            "ExpiresAt": ExpiresAt,
            "Ver": self._GetSessionVersion(),
        }
        RawJson = json.dumps(Payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        PayloadB64 = base64.urlsafe_b64encode(RawJson).decode("ascii").rstrip("=")
        Signature = hmac.new(
            self._GetSessionSigningKey(),
            PayloadB64.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        return f"{PayloadB64}.{Signature}"

    def ValidateSessionToken(self, Token: str | None) -> dict | None:
        if not Token or "." not in Token:
            return None

        PayloadB64, ProvidedSig = Token.rsplit(".", 1)
        ExpectedSig = hmac.new(
            self._GetSessionSigningKey(),
            PayloadB64.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(ProvidedSig, ExpectedSig):
            return None

        Padded = PayloadB64 + "=" * (-len(PayloadB64) % 4)
        try:
            Payload = json.loads(base64.urlsafe_b64decode(Padded.encode("ascii")).decode("utf-8"))
        except Exception:
            return None

        if int(Payload.get("Ver", 1)) != self._GetSessionVersion():
            return None

        ExpiresRaw = Payload.get("ExpiresAt")
        UserName = str(Payload.get("Username", "")).strip()
        if not ExpiresRaw or not UserName:
            return None

        try:
            ExpiresAt = datetime.fromisoformat(str(ExpiresRaw))
        except ValueError:
            return None

        if datetime.now(timezone.utc) > ExpiresAt:
            return None

        return self.GetUserByUsername(UserName)

    def RevokeSessionToken(self, Token: str | None) -> None:
        return None
