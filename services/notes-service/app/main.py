import os, time
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel
from motor.motor_asyncio import AsyncIOMotorClient
from jose import jwt, JWTError
from bson import ObjectId

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/notesdb")
JWT_SECRET = os.getenv("JWT_SECRET", "supersecretkey123")
JWT_ALGO = os.getenv("JWT_ALGORITHM", "HS256")

client = AsyncIOMotorClient(MONGO_URI)
db = client.get_default_database()
notes_col = db.get_collection("notes")

app = FastAPI(title="notes-service")

class NoteIn(BaseModel):
    title: str
    content: str = ""

async def get_user(authorization: str = Header(...)):
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, detail="Invalid header")
    token = authorization.split(" ")[1]
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])["sub"]
    except JWTError:
        raise HTTPException(401, detail="Invalid token")

@app.post("/notes")
async def create(note: NoteIn, user: str = Depends(get_user)):
    doc = {"title": note.title, "content": note.content, "owner": user, "created_at": time.time()}
    res = await notes_col.insert_one(doc)
    return {"id": str(res.inserted_id)}

@app.get("/notes")
async def list_notes(user: str = Depends(get_user)):
    out = []
    async for n in notes_col.find({"owner": user}).sort("created_at", -1):
        n["id"], n.pop("_id", None)
        out.append(n)
    return out

@app.delete("/notes/{note_id}")
async def delete(note_id: str, user: str = Depends(get_user)):
    res = await notes_col.delete_one({"_id": ObjectId(note_id), "owner": user})
    if not res.deleted_count:
        raise HTTPException(404, detail="Not found")
    return {"deleted": True}
