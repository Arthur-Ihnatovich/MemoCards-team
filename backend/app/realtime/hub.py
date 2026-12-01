"""Единственные на всё приложение экземпляры менеджера соединений и уведомлений."""
from app.realtime.contest import RealtimeContestEngine
from app.realtime.manager import ConnectionManager
from app.realtime.notifier import RealtimeNotifier

manager = ConnectionManager()
notifier = RealtimeNotifier(manager)
contest = RealtimeContestEngine(manager)  # ведущий соревнований (use case 2.7)
