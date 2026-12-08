"""Controller modul gamifikasi: bentuk response, tanpa akses ORM."""

from . import service


def get_profile(user) -> dict:
    return service.profile_payload(user)


def get_leaderboard(scope: str) -> dict:
    return service.leaderboard_payload(scope)


def get_badges(user) -> dict:
    return service.badges_payload(user)


def get_hearts(user) -> dict:
    from ..store import service as store_service

    return store_service.hearts_payload(user)

def get_daily_reward(user) -> dict:
    return service.daily_reward_payload(user)

def claim_daily_reward(user) -> dict:
    return service.claim_daily_reward(user)

def get_activity(user, weeks: int = 4) -> dict:
    return service.activity_payload(user, weeks)

def get_peers(user) -> dict:
    return service.peers_payload(user)

def get_daily_quests(user) -> dict:
    return service.daily_quests_payload(user)
