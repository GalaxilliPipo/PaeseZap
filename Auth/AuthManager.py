def LoadGroups(self) -> dict:
        if "Groups" in st.secrets:
            GroupsFromSecrets = {}
            for GroupId, RecordValue in st.secrets["Groups"].items():
                if isinstance(RecordValue, dict):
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
            RawMembers = RecordValue.get("Members", [])
            MembersList = [str(Member).strip() for Member in RawMembers]
            if UserName in MembersList:
                GroupName = str(RecordValue.get("Name", GroupId))
                UserGroups.append(
                    {
                        "GroupId": str(GroupId),
                        "Name": GroupName,
                        "Members": MembersList,
                        "RoomKey": f"group::{GroupId}",
                    }
                )
        return UserGroups
