import Link from "next/link";
import { revalidatePath } from "next/cache";
import { notFound } from "next/navigation";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type UserDetail = {
  userID: number;
  name: string;
  phone_number?: string | null;
  cases: number[];
};

async function getUser(userID: string): Promise<UserDetail> {
  const response = await fetch(`${API_BASE_URL}/users/${userID}`, { cache: "no-store" });
  if (response.status === 404) {
    notFound();
  }
  if (!response.ok) {
    throw new Error("Could not load user");
  }
  return response.json();
}

async function updateUser(formData: FormData) {
  "use server";

  const userID = formData.get("userID");
  const name = formData.get("name");
  const phoneNumber = formData.get("phone_number");
  if (!userID) {
    return;
  }

  const response = await fetch(`${API_BASE_URL}/users/${userID}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: typeof name === "string" ? name.trim() : undefined,
      phone_number: typeof phoneNumber === "string" ? phoneNumber.trim() : undefined,
    }),
  });

  if (!response.ok) {
    throw new Error("Could not update user");
  }

  revalidatePath("/users");
  revalidatePath(`/users/${userID}`);
  revalidatePath("/");
}

export default async function UserDetailPage({
  params,
}: {
  params: Promise<{ userID: string }>;
}) {
  const { userID } = await params;
  const user = await getUser(userID);

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>{user.name}</h1>
          <p className="subtitle">User {user.userID}</p>
        </div>
        <Link className="back" href="/users">
          Back to users
        </Link>
      </div>

      <section className="detail">
        <form className="edit-form" action={updateUser}>
          <input type="hidden" name="userID" value={user.userID} />
          <div className="form-grid">
            <label>
              <span>Name</span>
              <input name="name" defaultValue={user.name} />
            </label>
            <label>
              <span>Phone</span>
              <input name="phone_number" defaultValue={user.phone_number ?? ""} />
            </label>
          </div>
          <button className="button" type="submit">
            Update User
          </button>
        </form>

        <div className="meta">
          <div>
            <div className="label">User ID</div>
            <div className="value">{user.userID}</div>
          </div>
          <div>
            <div className="label">Phone</div>
            <div className="value">{user.phone_number || "Not provided"}</div>
          </div>
        </div>

        <div className="label">Cases</div>
        <ul className="notes">
          {user.cases.map((caseID) => (
            <li className="note" key={caseID}>
              <Link href={`/cases/${caseID}`}>Case {caseID}</Link>
            </li>
          ))}
          {user.cases.length === 0 ? <li className="note">No cases yet.</li> : null}
        </ul>
      </section>
    </main>
  );
}
