import Link from "next/link";
import { revalidatePath } from "next/cache";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const dynamic = "force-dynamic";

type CaseItem = {
  caseID: number;
  name: string;
  description: string[];
  status: "new" | "resolved";
  timestamp: string;
  userID: number;
  user_name: string;
  phone_number?: string | null;
};

async function getCases(): Promise<CaseItem[]> {
  const response = await fetch(`${API_BASE_URL}/cases`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("Could not load cases");
  }
  return response.json();
}

function applyCaseFilters(cases: CaseItem[], caseID?: string, userName?: string): CaseItem[] {
  const caseIDFilter = caseID?.trim();
  const userNameFilter = userName?.trim().toLowerCase();

  return cases.filter((caseItem) => {
    const matchesCaseID = caseIDFilter ? String(caseItem.caseID) === caseIDFilter : true;
    const matchesUserName = userNameFilter ? caseItem.user_name.toLowerCase().includes(userNameFilter) : true;
    return matchesCaseID && matchesUserName;
  });
}

async function resolveCase(formData: FormData) {
  "use server";

  const caseID = formData.get("caseID");
  if (!caseID) {
    return;
  }

  const response = await fetch(`${API_BASE_URL}/cases/${caseID}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: "resolved" }),
  });

  if (!response.ok) {
    throw new Error("Could not resolve case");
  }

  revalidatePath("/");
}

export default async function CasesPage({
  searchParams,
}: {
  searchParams: Promise<{ caseID?: string; userName?: string }>;
}) {
  const { caseID, userName } = await searchParams;
  const cases = await getCases();
  const filteredCases = applyCaseFilters(cases, caseID, userName);
  const hasFilters = Boolean(caseID?.trim() || userName?.trim());

  return (
    <main className="shell">
      <div className="topbar">
        <div>
          <h1>Cases</h1>
          <p className="subtitle">Voice-created service requests from the local API.</p>
        </div>
      </div>

      <form className="filters" action="/">
        <label>
          <span>Case ID</span>
          <input name="caseID" inputMode="numeric" defaultValue={caseID ?? ""} placeholder="Exact case ID" />
        </label>
        <label>
          <span>User Name</span>
          <input name="userName" defaultValue={userName ?? ""} placeholder="Resident name" />
        </label>
        <button className="button" type="submit">
          Search
        </button>
        {hasFilters ? (
          <Link className="button secondary" href="/">
            Clear
          </Link>
        ) : null}
      </form>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Case ID</th>
              <th>Case Name</th>
              <th>Resident</th>
              <th>Status</th>
              <th>Latest Detail</th>
              <th>Created</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {filteredCases.map((caseItem) => (
              <tr key={caseItem.caseID}>
                <td>{caseItem.caseID}</td>
                <td>{caseItem.name}</td>
                <td>{caseItem.user_name}</td>
                <td>
                  <span className={`badge badge-${caseItem.status}`}>{caseItem.status}</span>
                </td>
                <td>{caseItem.description.at(-1) ?? ""}</td>
                <td>{new Date(caseItem.timestamp).toLocaleString()}</td>
                <td className="actions">
                  <Link className="button" href={`/cases/${caseItem.caseID}`}>
                    Details
                  </Link>
                  <form action={resolveCase}>
                    <input type="hidden" name="caseID" value={caseItem.caseID} />
                    <button className="button secondary" type="submit" disabled={caseItem.status === "resolved"}>
                      Resolve
                    </button>
                  </form>
                </td>
              </tr>
            ))}
            {cases.length === 0 ? (
              <tr>
                <td colSpan={7}>No cases yet. Start a voice session and create one.</td>
              </tr>
            ) : null}
            {cases.length > 0 && filteredCases.length === 0 ? (
              <tr>
                <td colSpan={7}>No cases match those filters.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </main>
  );
}
