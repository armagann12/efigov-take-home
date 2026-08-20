import Link from "next/link";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type ConversationItem = {
  conversationID: number;
  userID: number;
  user_name: string;
  conversation: { speaker: string; text: string }[];
  timestamp: string;
  action: "Create New Case" | "Update Existing Case";
};

async function getConversations(): Promise<ConversationItem[]> {
  const response = await fetch(`${API_BASE_URL}/conversations`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("Could not load conversations");
  }
  return response.json();
}

export default async function ConversationsPage() {
  const conversations = await getConversations();

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>Conversations</h1>
          <p className="subtitle">Voice-agent interactions recorded by action.</p>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>User</th>
              <th>Action</th>
              <th>Messages</th>
              <th>Timestamp</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {conversations.map((conversation) => (
              <tr key={conversation.conversationID}>
                <td>{conversation.conversationID}</td>
                <td>{conversation.user_name}</td>
                <td>{conversation.action}</td>
                <td>{conversation.conversation.length}</td>
                <td>{new Date(conversation.timestamp).toLocaleString()}</td>
                <td>
                  <Link className="button" href={`/conversations/${conversation.conversationID}`}>
                    Details
                  </Link>
                </td>
              </tr>
            ))}
            {conversations.length === 0 ? (
              <tr>
                <td colSpan={6}>No conversations yet.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </main>
  );
}
