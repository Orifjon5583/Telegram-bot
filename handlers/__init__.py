from .user import router as user_router
from .admin import router as admin_router
from .super_admin import router as super_admin_router
from .chat_id import router as chat_id_router

__all__ = [
    "user_router",
    "admin_router",
    "super_admin_router",
    "chat_id_router",
]
