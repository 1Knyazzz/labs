from fastapi import FastAPI
from pydantic import BaseModel, EmailStr

app = FastAPI(title="Notification Service")


class Notification(BaseModel):
    user_id: int
    email: EmailStr
    message: str


@app.post("/notify/")
async def accept_notification(notification: Notification):
    return {"status": "accepted", "user_id": notification.user_id}
