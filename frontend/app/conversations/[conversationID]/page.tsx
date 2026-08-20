import Link from "next/link";
import { notFound } from "next/navigation";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type ConversationDetail = {
  conversationID: number;
  userID: number;
  user_name: string;
  conversation: { speaker: string; text: string }[];
  timestamp: string;
  action: "Create New Case" | "Update Existing Case";
};

async function getConversation(conversationID: string): Promise<ConversationDetail> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationID}`, {
    cache: "no-store",
  });
  if (response.status === 404) {
    notFound();
  }
  if (!response.ok) {
    throw new Error("Could not load conversation");
  }
  return response.json();
}

export default async function ConversationDetailPage({
  params,
}: {
  params: Promise<{ conversationID: string }>;
}) {
  const { conversationID } = await params;
  const conversation = await getConversation(conversationID);

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>Conversation {conversation.conversationID}</h1>
          <p className="subtitle">{conversation.action}</p>
        </div>
        <Link className="back" href="/conversations">
          Back to conversations
        </Link>
      </div>

      <section className="detail">
        <div className="meta">
          <div>
            <div className="label">User</div>
            <div className="value">
              <Link href={`/users/${conversation.userID}`}>{conversation.user_name}</Link>
            </div>
          </div>
          <div>
            <div className="label">Timestamp</div>
            <div className="value">{new Date(conversation.timestamp).toLocaleString()}</div>
          </div>
          <div>
            <div className="label">Action</div>
            <div className="value">{conversation.action}</div>
          </div>
          <div>
            <div className="label">Messages</div>
            <div className="value">{conversation.conversation.length}</div>
          </div>
        </div>

        <div className="label">Conversation JSON</div>
        <pre className="json-block">{JSON.stringify(conversation.conversation, null, 2)}</pre>
      </section>
    </main>
  );
}
