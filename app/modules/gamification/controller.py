"""Controller modul gamifikasi: bentuk response, tanpa akses ORM."""

from . import service


def get_profile(user) -> dict:
    return service.profile_payload(user)


def get_leaderboard(scope: str) -> dict:
    return service.leaderboard_payload(scope)


def get_badges(user) -> dict:
    return service.badges_payload(user)
