"""
Lists the chat models the current user may use, and whether the choice is locked by the admin.
"""
from fastapi import APIRouter, Depends

from app.api.deps import active_user
from app.models import User
from app.services.llm.model_policy import model_policy

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
async def list_models(user: User = Depends(active_user)):
    models = await model_policy.allowed(user)
    personal = model_policy.personal_default(user)
    return {
        "default": await model_policy.resolve(user),
        "org_default": await model_policy.default(),
        "personal_default": personal if personal in {m.id for m in models} else None,
        "locked": model_policy.locked(user),
        "models": [{"id": m.id, "name": m.name, "description": m.description, "provider": m.provider,
                    "owned_by": m.owned_by} for m in models],
    }
