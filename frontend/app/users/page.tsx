import Link from "next/link";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type UserItem = {
  userID: number;
  name: string;
  phone_number?: string | null;
  cases: number[];
};

async function getUsers(): Promise<UserItem[]> {
  const response = await fetch(`${API_BASE_URL}/users`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("Could not load users");
  }
  return response.json();
}

export default async function UsersPage() {
  const users = await getUsers();

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>Users</h1>
          <p className="subtitle">Residents known to the local backend.</p>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>User ID</th>
              <th>Name</th>
              <th>Phone</th>
              <th>Cases</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.userID}>
                <td>{user.userID}</td>
                <td>{user.name}</td>
                <td>{user.phone_number || "Not provided"}</td>
                <td>{user.cases.length}</td>
                <td>
                  <Link className="button" href={`/users/${user.userID}`}>
                    Details
                  </Link>
                </td>
              </tr>
            ))}
            {users.length === 0 ? (
              <tr>
                <td colSpan={5}>No users yet.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </main>
  );
}
