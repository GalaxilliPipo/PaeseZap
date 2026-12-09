self.addEventListener("install", (event) => {
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(self.clients.claim());
});

self.addEventListener("push", (event) => {
    let Payload = {
        title: "PaeseZap",
        body: "Você recebeu uma nova mensagem.",
        url: "/"
    };

    if (event.data) {
        try {
            Payload = { ...Payload, ...event.data.json() };
        } catch (Err) {
            Payload.body = event.data.text();
        }
    }

    event.waitUntil(
        self.registration.showNotification(Payload.title, {
            body: Payload.body,
            tag: Payload.tag || "paesezap-push",
            renotify: true,
            data: { url: Payload.url || "/" }
        })
    );
});

self.addEventListener("notificationclick", (event) => {
    event.notification.close();
    const TargetUrl = (event.notification.data && event.notification.data.url) || "/";

    event.waitUntil(
        self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ClientsList) => {
            for (const Client of ClientsList) {
                if ("focus" in Client) {
                    return Client.focus();
                }
            }
            if (self.clients.openWindow) {
                return self.clients.openWindow(TargetUrl);
            }
        })
    );
});
