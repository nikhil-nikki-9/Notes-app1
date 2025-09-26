import os, time
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, EmailStr
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext
from jose import jwt, JWTError

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/notesdb")
JWT_SECRET = os.getenv("JWT_SECRET", "supersecretkey123")
JWT_ALGO = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXP = int(os.getenv("JWT_EXP_SECONDS", "3600"))

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

app = FastAPI(title="user-service")
client = AsyncIOMotorClient(MONGO_URI)
db = client.get_default_database()
users_col = db.get_collection("users")

class RegisterIn(BaseModel):
    username: str
    email: EmailStr
    password: str

class LoginIn(BaseModel):
    username: str
    password: str

@app.on_event("startup")
async def startup():
    await users_col.create_index("username", unique=True)
    await users_col.create_index("email", unique=True)

@app.post("/register")
async def register(payload: RegisterIn):
    if await users_col.find_one({"username": payload.username}):
        raise HTTPException(400, detail="Username already exists")
    if await users_col.find_one({"email": payload.email}):
        raise HTTPException(400, detail="Email already registered")

    hashed = pwd_ctx.hash(payload.password)
    await users_col.insert_one({
        "username": payload.username,
        "email": payload.email,
        "password": hashed,
        "created_at": time.time()
    })
    return {"msg": "registered", "username": payload.username}

@app.post("/login")
async def login(payload: LoginIn):
    user = await users_col.find_one({"username": payload.username})
    if not user or not pwd_ctx.verify(payload.password, user["password"]):
        raise HTTPException(401, detail="Invalid username or password")

    now = int(time.time())
    token = jwt.encode({"sub": user["username"], "exp": now + JWT_EXP}, JWT_SECRET, algorithm=JWT_ALGO)
    return {"access_token": token, "token_type": "bearer"}

@app.get("/me")
async def me(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        return {"username": payload["sub"]}
    except JWTError:
        raise HTTPException(401, detail="Invalid token")
