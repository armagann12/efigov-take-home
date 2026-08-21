import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .db import case_from_row, conversation_from_row, get_connection, init_db, user_from_row

app = FastAPI(title="Effigov Take Home API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UserLookup(BaseModel):
    phone_number: str
    name: str | None = None


class UserUpdate(BaseModel):
    name: str | None = None
    phone_number: str | None = None


class CaseCreate(BaseModel):
    user_name: str
    case_name: str
    description: str
    phone_number: str | None = None


class CaseUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: str | None = None


class CaseStatusUpdate(BaseModel):
    status: str


class ConversationCreate(BaseModel):
    userID: int
    conversation: list[dict]
    action: str


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def get_or_create_user(name: str, phone_number: str | None = None) -> dict:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="Name is required")

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(name) = lower(?)",
            (cleaned_name,),
        ).fetchone()
        if row:
            user = user_from_row(row)
            if phone_number and not user["phone_number"]:
                conn.execute(
                    "UPDATE users SET phone_number = ? WHERE userID = ?",
                    (phone_number, user["userID"]),
                )
                user["phone_number"] = phone_number
            return user

        cursor = conn.execute(
            "INSERT INTO users (name, phone_number, cases) VALUES (?, ?, ?)",
            (cleaned_name, phone_number, "[]"),
        )
        return {
            "userID": cursor.lastrowid,
            "name": cleaned_name,
            "phone_number": phone_number,
            "cases": [],
        }


def get_or_create_user_by_phone(phone_number: str, name: str | None = None) -> dict:
    cleaned_phone_number = phone_number.strip()
    if not cleaned_phone_number:
        raise HTTPException(status_code=400, detail="Phone number is required")

    cleaned_name = name.strip() if name else f"Caller {cleaned_phone_number}"
    if not cleaned_name:
        cleaned_name = f"Caller {cleaned_phone_number}"

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE phone_number = ?",
            (cleaned_phone_number,),
        ).fetchone()
        if row:
            user = user_from_row(row)
            if name and user["name"].startswith("Caller "):
                conn.execute(
                    "UPDATE users SET name = ? WHERE userID = ?",
                    (cleaned_name, user["userID"]),
                )
                user["name"] = cleaned_name
            return user

        cursor = conn.execute(
            "INSERT INTO users (name, phone_number, cases) VALUES (?, ?, ?)",
            (cleaned_name, cleaned_phone_number, "[]"),
        )
        return {
            "userID": cursor.lastrowid,
            "name": cleaned_name,
            "phone_number": cleaned_phone_number,
            "cases": [],
        }


@app.post("/users/lookup")
def lookup_user(payload: UserLookup) -> dict:
    user = get_or_create_user_by_phone(payload.phone_number, payload.name)
    return {"user": user, "has_cases": len(user["cases"]) > 0}


@app.get("/users")
def list_users() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY userID DESC").fetchall()
    return [user_from_row(row) for row in rows]


@app.get("/users/{user_id}")
def get_user(user_id: int) -> dict:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE userID = ?", (user_id,)).fetchone()
    user = user_from_row(row)
    if user is None:
        raise HTTPException(status_code=404, detail="User does not exist")
    return user


@app.patch("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate) -> dict:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE userID = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User does not exist")

        updates = []
        values = []
        if payload.name is not None:
            cleaned_name = payload.name.strip()
            if not cleaned_name:
                raise HTTPException(status_code=400, detail="Name is required")
            updates.append("name = ?")
            values.append(cleaned_name)
        if payload.phone_number is not None:
            updates.append("phone_number = ?")
            values.append(payload.phone_number.strip() or None)

        if updates:
            values.append(user_id)
            try:
                conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE userID = ?", values)
            except Exception as exc:
                if "UNIQUE constraint failed" in str(exc):
                    raise HTTPException(status_code=400, detail="A user with that name already exists") from exc
                raise

    return get_user(user_id)


@app.get("/cases")
def list_cases() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT cases.*, users.name AS user_name, users.phone_number
            FROM cases
            JOIN users ON users.userID = cases.userID
            ORDER BY cases.timestamp DESC, cases.caseID DESC
            """
        ).fetchall()
    cases = []
    for row in rows:
        item = case_from_row(row)
        item["user_name"] = row["user_name"]
        item["phone_number"] = row["phone_number"]
        cases.append(item)
    return cases


@app.get("/cases/{case_id}")
def get_case(case_id: int) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT cases.*, users.name AS user_name, users.phone_number
            FROM cases
            JOIN users ON users.userID = cases.userID
            WHERE cases.caseID = ?
            """,
            (case_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Case does not exist")
    item = case_from_row(row)
    item["user_name"] = row["user_name"]
    item["phone_number"] = row["phone_number"]
    return item


@app.post("/cases")
def create_case(payload: CaseCreate) -> dict:
    if payload.phone_number:
        user = get_or_create_user_by_phone(payload.phone_number, payload.user_name)
    else:
        user = get_or_create_user(payload.user_name)
    description = [payload.description.strip()]
    if not payload.case_name.strip() or not description[0]:
        raise HTTPException(status_code=400, detail="Case name and description are required")

    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO cases (name, description, status, userID) VALUES (?, ?, ?, ?)",
            (payload.case_name.strip(), json.dumps(description), "new", user["userID"]),
        )
        case_id = cursor.lastrowid
        cases = [*user["cases"], case_id]
        conn.execute(
            "UPDATE users SET cases = ? WHERE userID = ?",
            (json.dumps(cases), user["userID"]),
        )

    return get_case(case_id)


@app.patch("/cases/{case_id}/status")
def update_case_status(case_id: int, payload: CaseStatusUpdate) -> dict:
    status = payload.status.strip().lower()
    if status not in {"new", "resolved"}:
        raise HTTPException(status_code=400, detail="Status must be new or resolved")

    with get_connection() as conn:
        row = conn.execute("SELECT * FROM cases WHERE caseID = ?", (case_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Case does not exist")
        conn.execute("UPDATE cases SET status = ? WHERE caseID = ?", (status, case_id))

    return get_case(case_id)


@app.patch("/cases/{case_id}")
def update_case(case_id: int, payload: CaseUpdate) -> dict:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM cases WHERE caseID = ?", (case_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Case does not exist")

        updates = []
        values = []
        if payload.name is not None:
            case_name = payload.name.strip()
            if not case_name:
                raise HTTPException(status_code=400, detail="Case name is required")
            updates.append("name = ?")
            values.append(case_name)
        if payload.status is not None:
            status = payload.status.strip().lower()
            if status not in {"new", "resolved"}:
                raise HTTPException(status_code=400, detail="Status must be new or resolved")
            updates.append("status = ?")
            values.append(status)
        if payload.description is not None:
            addition = payload.description.strip()
            if not addition:
                raise HTTPException(status_code=400, detail="Description is required")
            descriptions = case_from_row(row)["description"]
            descriptions.append(addition)
            updates.append("description = ?")
            values.append(json.dumps(descriptions))

        if not updates:
            raise HTTPException(status_code=400, detail="No case fields provided")

        values.append(case_id)
        conn.execute(f"UPDATE cases SET {', '.join(updates)} WHERE caseID = ?", values)

    return get_case(case_id)


@app.get("/conversations")
def list_conversations() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT conversations.*, users.name AS user_name
            FROM conversations
            JOIN users ON users.userID = conversations.userID
            ORDER BY conversations.timestamp DESC, conversations.conversationID DESC
            """
        ).fetchall()
    conversations = []
    for row in rows:
        item = conversation_from_row(row)
        item["user_name"] = row["user_name"]
        conversations.append(item)
    return conversations


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: int) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT conversations.*, users.name AS user_name
            FROM conversations
            JOIN users ON users.userID = conversations.userID
            WHERE conversations.conversationID = ?
            """,
            (conversation_id,),
        ).fetchone()
    item = conversation_from_row(row)
    if item is None:
        raise HTTPException(status_code=404, detail="Conversation does not exist")
    item["user_name"] = row["user_name"]
    return item


@app.post("/conversations")
def create_conversation(payload: ConversationCreate) -> dict:
    if payload.action not in {"Create New Case", "Update Existing Case"}:
        raise HTTPException(status_code=400, detail="Invalid conversation action")

    with get_connection() as conn:
        user = conn.execute("SELECT * FROM users WHERE userID = ?", (payload.userID,)).fetchone()
        if user is None:
            raise HTTPException(status_code=404, detail="User does not exist")
        cursor = conn.execute(
            "INSERT INTO conversations (userID, conversation, action) VALUES (?, ?, ?)",
            (payload.userID, json.dumps(payload.conversation), payload.action),
        )

    return get_conversation(cursor.lastrowid)
