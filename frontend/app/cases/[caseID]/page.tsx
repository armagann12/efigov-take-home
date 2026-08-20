import Link from "next/link";
import { revalidatePath } from "next/cache";
import { notFound } from "next/navigation";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type CaseDetail = {
  caseID: number;
  name: string;
  description: string[];
  status: "new" | "resolved";
  timestamp: string;
  userID: number;
  user_name: string;
  phone_number?: string | null;
};

async function getCase(caseID: string): Promise<CaseDetail> {
  const response = await fetch(`${API_BASE_URL}/cases/${caseID}`, { cache: "no-store" });
  if (response.status === 404) {
    notFound();
  }
  if (!response.ok) {
    throw new Error("Could not load case");
  }
  return response.json();
}

async function updateCase(formData: FormData) {
  "use server";

  const caseID = formData.get("caseID");
  const name = formData.get("name");
  const status = formData.get("status");
  const description = formData.get("description");
  if (!caseID) {
    return;
  }

  const body: { name?: string; status?: string; description?: string } = {};
  if (typeof name === "string" && name.trim()) {
    body.name = name.trim();
  }
  if (typeof status === "string" && status.trim()) {
    body.status = status;
  }
  if (typeof description === "string" && description.trim()) {
    body.description = description.trim();
  }

  const response = await fetch(`${API_BASE_URL}/cases/${caseID}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    throw new Error("Could not update case");
  }

  revalidatePath("/");
  revalidatePath(`/cases/${caseID}`);
}

export default async function CaseDetailPage({
  params,
}: {
  params: Promise<{ caseID: string }>;
}) {
  const { caseID } = await params;
  const caseItem = await getCase(caseID);

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>Case {caseItem.caseID}</h1>
          <p className="subtitle">{caseItem.name}</p>
        </div>
        <Link className="back" href="/">
          Back to cases
        </Link>
      </div>

      <section className="detail">
        <form className="edit-form" action={updateCase}>
          <input type="hidden" name="caseID" value={caseItem.caseID} />
          <div className="form-grid">
            <label>
              <span>Case Name</span>
              <input name="name" defaultValue={caseItem.name} />
            </label>
            <label>
              <span>Status</span>
              <select name="status" defaultValue={caseItem.status}>
                <option value="new">New</option>
                <option value="resolved">Resolved</option>
              </select>
            </label>
          </div>
          <label>
            <span>Add Detail</span>
            <textarea name="description" rows={4} placeholder="Add another note to this case" />
          </label>
          <button className="button" type="submit">
            Update Case
          </button>
        </form>

        <div className="meta">
          <div>
            <div className="label">Resident</div>
            <div className="value">{caseItem.user_name}</div>
          </div>
          <div>
            <div className="label">Created</div>
            <div className="value">{new Date(caseItem.timestamp).toLocaleString()}</div>
          </div>
          <div>
            <div className="label">Status</div>
            <div className="value">
              <span className={`badge badge-${caseItem.status}`}>{caseItem.status}</span>
            </div>
          </div>
          <div>
            <div className="label">User ID</div>
            <div className="value">{caseItem.userID}</div>
          </div>
          <div>
            <div className="label">Phone</div>
            <div className="value">{caseItem.phone_number || "Not provided"}</div>
          </div>
        </div>

        <div className="label">Details</div>
        <ul className="notes">
          {caseItem.description.map((detail, index) => (
            <li className="note" key={`${detail}-${index}`}>
              {detail}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
