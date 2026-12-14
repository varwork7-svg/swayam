from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, contacts, health, incidents, notifications, volunteers

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(contacts.router)
api_router.include_router(incidents.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
api_router.include_router(volunteers.router)

