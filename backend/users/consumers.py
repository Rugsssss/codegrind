from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth import get_user_model

from . import presence


class PresenceConsumer(AsyncJsonWebsocketConsumer):
    """ws/presence/: one socket per open tab.

    Server -> client messages:
      {"type": "snapshot", "users": [status, ...]}   once, right after connecting
      {"type": "presence", ...status}                whenever someone visible changes
    where status = {"id", "username", "online", "last_seen"}.
    """

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            # 4401 = not logged in; the client stops reconnecting on this code.
            await self.close(code=4401)
            return

        self.user_id = user.id
        await self.channel_layer.group_add(presence.group_name(user.id), self.channel_name)
        await self.accept()

        if presence.connected(user.id):
            await self._announce()

        users = await database_sync_to_async(self._snapshot)()
        await self.send_json({"type": "snapshot", "users": users})

    async def disconnect(self, code):
        if not hasattr(self, "user_id"):
            return
        await self.channel_layer.group_discard(presence.group_name(self.user_id), self.channel_name)
        if presence.disconnected(self.user_id):
            await database_sync_to_async(presence.touch_last_seen)(self.user_id)
            await self._announce()

    async def receive_json(self, content, **kwargs):
        # Client -> server: {"type": "refresh"} asks for a fresh snapshot
        # (e.g. after accepting a friend request).
        if content.get("type") == "refresh":
            users = await database_sync_to_async(self._snapshot)()
            await self.send_json({"type": "snapshot", "users": users})

    async def presence_update(self, event):
        """Group message from presence.broadcast / _announce -> this socket."""
        await self.send_json(event["payload"])

    # --- helpers -------------------------------------------------------------

    def _user(self):
        return get_user_model().objects.get(pk=self.user_id)

    def _snapshot(self):
        return presence.snapshot(self._user())

    async def _announce(self):
        message, groups = await database_sync_to_async(
            lambda: presence.presence_messages(self._user())
        )()
        for group in groups:
            await self.channel_layer.group_send(group, message)
