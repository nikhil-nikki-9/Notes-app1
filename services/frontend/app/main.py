import os, httpx
from fastapi import FastAPI, Request, Form, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

USER_SERVICE = os.getenv("USER_SERVICE_URL", "http://user-service:80")
NOTES_SERVICE = os.getenv("NOTES_SERVICE_URL", "http://notes-service:80")

app = FastAPI(title="frontend")
templates = Jinja2Templates(directory="app/templates")

@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})

@app.get("/register")
async def reg_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request, "error": None})

@app.post("/register")
async def register(request: Request, username: str = Form(...), email: str = Form(...), password: str = Form(...)):
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post(f"{USER_SERVICE}/register", json={"username": username,"email": email,"password": password})
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            return templates.TemplateResponse("register.html", {"request": request, "error": e.response.json().get("detail", str(e))})
    return RedirectResponse("/", status.HTTP_303_SEE_OTHER)

@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post(f"{USER_SERVICE}/login", json={"username": username,"password": password})
            r.raise_for_status()
            token = r.json()["access_token"]
        except httpx.HTTPStatusError as e:
            return templates.TemplateResponse("login.html", {"request": request, "error": e.response.json().get("detail", str(e))})
    resp = RedirectResponse("/notes", status.HTTP_303_SEE_OTHER)
    resp.set_cookie("access_token", token, httponly=True)
    return resp

@app.get("/notes")
async def notes(request: Request):
    token = request.cookies.get("access_token")
    if not token: return RedirectResponse("/", status.HTTP_303_SEE_OTHER)
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(f"{NOTES_SERVICE}/notes", headers=headers)
            r.raise_for_status()
            notes = r.json()
        except Exception: notes = []
    return templates.TemplateResponse("notes.html", {"request": request, "notes": notes})

@app.post("/notes")
async def add_note(request: Request, title: str = Form(...), content: str = Form("")):
    token = request.cookies.get("access_token")
    if not token: return RedirectResponse("/", status.HTTP_303_SEE_OTHER)
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        await client.post(f"{NOTES_SERVICE}/notes", json={"title": title,"content": content}, headers=headers)
    return RedirectResponse("/notes", status.HTTP_303_SEE_OTHER)

@app.get("/logout")
async def logout():
    resp = RedirectResponse("/", status.HTTP_303_SEE_OTHER)
    resp.delete_cookie("access_token")
    return resp
