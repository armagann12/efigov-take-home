# Effigov Take Home Demo

This project is a local customer-service workflow demo for Effigov. It has three pieces:

- `agent.py`: LiveKit voice agent that talks to residents and calls backend tools.
- `backend/`: FastAPI API backed by SQLite.
- `frontend/`: Next.js internal dashboard for viewing and triaging cases.

## Database Schema

SQLite database: `backend/effigov.db`

### `users`

Stores residents who have called the system.

| Column | Type | Notes |
| --- | --- | --- |
| `userID` | integer | Primary key |
| `name` | text | Required display name; voice lookups provide this when creating a new user |
| `phone_number` | text | Used by the voice agent to look up existing residents |
| `cases` | text | JSON array of related case IDs |

### `cases`

Stores service requests created or updated by the voice agent and dashboard.

| Column | Type | Notes |
| --- | --- | --- |
| `caseID` | integer | Primary key |
| `name` | text | Case title |
| `description` | text | JSON array of notes/details |
| `status` | text | `new` or `resolved` |
| `timestamp` | text | Created timestamp |
| `userID` | integer | Foreign key to `users.userID` |

### `conversations`

Stores completed voice interactions for review in the dashboard.

| Column | Type | Notes |
| --- | --- | --- |
| `conversationID` | integer | Primary key |
| `userID` | integer | Foreign key to `users.userID` |
| `conversation` | text | JSON array of `{ speaker, text }` messages |
| `timestamp` | text | Created timestamp |
| `action` | text | `Create New Case` or `Update Existing Case` |

## Voice Agent Flow

The agent starts every call with:

```text
Welcome to Effigov. May I learn your name?
```

After the caller gives a name, the agent asks:

```text
Thank you. May I learn your phone number?
```

After the caller gives a phone number, the agent calls `lookup_user(name, phone_number)`. The backend looks up the resident using only the phone number. If no user exists for that phone number, it creates one with the provided name and phone number.

### New User Or User With No Cases

1. Agent says:

   ```text
   Welcome to Effigov. Let's create your case. Can you provide a name for your case?
   ```

2. Caller gives a specific case name.
3. Agent asks:

   ```text
   Please provide a description.
   ```

4. Caller gives the issue description.
5. Agent calls `create_case(case_name, description)`.
6. Backend creates a case and records the conversation.
7. Agent says:

   ```text
   Thank you your case has been created. Case ID: <caseID>. Have a good day.
   ```

### Existing User With Cases

1. Agent says:

   ```text
   I found your existing cases. Would you like to create a new case or update an existing one?
   ```

2. If the caller chooses a new case, the agent follows the new-case flow above.
3. If the caller chooses to update an existing case, the agent asks for the case number.
4. Agent calls `get_case(case_id)`.

If the case does not exist:

```text
Case does not exist.
```

If the case exists:

```text
Case ID <caseID>, case name <case name>, please tell me additional details you want to add for this case.
```

The caller gives additional details, then the agent calls `update_case(case_id, description)`. The backend appends the new note and records the conversation. The agent finishes with:

```text
Thanks I added additional description for case <caseID>. Have a great day.
```

## Agent Tool Safety

The `create_case` tool requires both a specific case name and a description. If the model calls it too early with a generic phrase like `create a new case`, the tool refuses to write to the database and asks for the case name instead.

## Dashboard Behavior

The dashboard supports:

- Viewing all cases.
- Filtering cases by exact case ID.
- Filtering cases by resident name.
- Opening an individual case.
- Viewing resident, status, created timestamp, phone placeholder, and all notes.
- Appending staff notes to a case.
- Marking a case as resolved.
- Viewing users and their related case IDs.
- Viewing saved voice conversations.

## API Overview

- `POST /users/lookup`: Look up or create a user by phone number.
- `GET /users`: List users.
- `GET /users/{user_id}`: Get one user.
- `PATCH /users/{user_id}`: Update user fields.
- `GET /cases`: List cases with resident info.
- `GET /cases/{case_id}`: Get one case.
- `POST /cases`: Create a case.
- `PATCH /cases/{case_id}`: Update case name, status, or append a note.
- `PATCH /cases/{case_id}/status`: Update only case status.
- `GET /conversations`: List saved voice interactions.
- `GET /conversations/{conversation_id}`: Get one saved voice interaction.
- `POST /conversations`: Save a completed voice interaction.
