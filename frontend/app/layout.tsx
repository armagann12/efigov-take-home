import "./globals.css";
import Link from "next/link";

export const metadata = {
  title: "Effigov Cases",
  description: "Local case dashboard for the Effigov take home",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <div className="app-frame">
          <aside className="sidebar">
            <div className="brand">Effigov</div>
            <nav className="nav">
              <Link href="/">Cases</Link>
              <Link href="/users">Users</Link>
              <Link href="/conversations">Conversations</Link>
            </nav>
          </aside>
          {children}
        </div>
      </body>
    </html>
  );
}
