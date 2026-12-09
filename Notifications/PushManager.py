import json
import streamlit as st
from pywebpush import WebPushException, webpush
from Storage.MessageDatabase import MessageDatabase


class PushNotificationService:
    def __init__(self, MessageDb: MessageDatabase):
        self.MessageDb = MessageDb

    def _GetVapidConfig(self) -> tuple[str, str, str]:
        PublicKey = str(st.secrets.get("VAPID_PUBLIC_KEY", "")).strip()
        PrivateKey = str(st.secrets.get("VAPID_PRIVATE_KEY", "")).strip()
        Subject = str(
            st.secrets.get("VAPID_SUBJECT", "mailto:admin@paesezap.app")
        ).strip()
        return PublicKey, PrivateKey, Subject

    def IsConfigured(self) -> bool:
        PublicKey, PrivateKey, _ = self._GetVapidConfig()
        return bool(PublicKey and PrivateKey)

    def NotifyRecipients(
        self,
        RecipientUsernames: list[str],
        TitleText: str,
        BodyText: str,
        TagId: str = "paesezap-msg",
    ) -> None:
        PublicKey, PrivateKey, Subject = self._GetVapidConfig()
        if not PublicKey or not PrivateKey:
            return

        Subscriptions = self.MessageDb.GetPushSubscriptionsForUsers(RecipientUsernames)
        if not Subscriptions:
            return

        Payload = json.dumps(
            {
                "title": TitleText,
                "body": BodyText,
                "tag": TagId,
                "url": "/",
            },
            ensure_ascii=False,
        )

        for Entry in Subscriptions:
            Endpoint = Entry["Endpoint"]
            SubInfo = Entry["Subscription"]
            try:
                webpush(
                    subscription_info=SubInfo,
                    data=Payload,
                    vapid_private_key=PrivateKey,
                    vapid_claims={"sub": Subject},
                    ttl=86400,
                )
            except WebPushException as Err:
                StatusCode = Err.response.status_code if Err.response is not None else None
                if StatusCode in (404, 410):
                    self.MessageDb.RemovePushSubscription(Endpoint)
