"use client";

import Link from "next/link";

export function AuthLinks() {
  return (
    <>
      <Link href="/cases" className="btn-quiet">My cases</Link>
      <Link href="/cases/new" className="btn-primary">Get started</Link>
    </>
  );
}
