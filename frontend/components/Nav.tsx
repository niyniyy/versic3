"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Home" },
  { href: "/song", label: "Song Analyser" },
  { href: "/analyse", label: "Practice" },
  { href: "/tab", label: "Tab Studio" },
  { href: "/journal", label: "Journal" },
  { href: "/ask", label: "Ask Versic" },
];

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="nav">
      <Link href="/" className="brand">&#127800; versic</Link>
      {LINKS.map((l) => (
        <Link key={l.href} href={l.href} className={"link" + (path === l.href ? " active" : "")}>
          {l.label}
        </Link>
      ))}
    </nav>
  );
}
