import threading
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from django.utils import timezone


# Don't write last_seen to the database on every request: once a minute is plenty.
LAST_SEEN_RESOLUTION = timedelta(minutes=1)


_connections: dict[int, int] = {}
_lock = threading.Lock()


def connected(user_id):
    """Register an open socket. True if it's the user's first (just came online)."""
    with _lock:
        _connections[user_id] = _connections.get(user_id, 0) + 1
        return _connections[user_id] == 1


def disconnected(user_id):
    """Unregister a socket. True if it was the user's last (just went offline)."""
    with _lock:
        remaining = _connections.get(user_id, 0) - 1
        if remaining > 0:
            _connections[user_id] = remaining
            return False
        _connections.pop(user_id, None)
        return True


def reset():
    """Forget all sockets (tests)."""
    with _lock:
        _connections.clear()


def is_online(user):
    return bool(user.show_online) and user.id in _connections


def visible_last_seen(user):
    """last_seen, hidden for users who chose to appear offline."""
    return user.last_seen if user.show_online else None


def group_name(user_id):
    return f"presence_{user_id}"


def audience_ids(user):
    """Who sees this user's status: friends and current study-group members."""
    from social.models import GroupMembership  # social imports this module
    from social.services import active_group, friend_ids

    ids = set(friend_ids(user))
    group = active_group(user)
    if group:
        ids.update(
            group.memberships
            .filter(status=GroupMembership.Status.ACTIVE)
            .values_list("user_id", flat=True)
        )
    ids.discard(user.id)
    return ids


def status_payload(user):
    last_seen = visible_last_seen(user)
    return {
        "id": user.id,
        "username": user.username,
        "online": is_online(user),
        "last_seen": last_seen.isoformat() if last_seen else None,
    }


def snapshot(user):
    """Current status of everyone this user can see (sent when a socket opens)."""
    users = get_user_model().objects.filter(id__in=audience_ids(user))
    return [status_payload(u) for u in users.order_by("username")]


def presence_messages(user):
    """(message, group names) announcing this user's current status."""
    message = {
        "type": "presence.update",
        "payload": {"type": "presence", **status_payload(user)},
    }
    return message, [group_name(uid) for uid in audience_ids(user)]


def broadcast(user):
    """Tell everyone who can see `user` their current status (sync callers)."""
    layer = get_channel_layer()
    if layer is None:
        return
    message, groups = presence_messages(user)
    for group in groups:
        async_to_sync(layer.group_send)(group, message)


def touch_last_seen(user_id):
    get_user_model().objects.filter(pk=user_id).update(last_seen=timezone.now())
