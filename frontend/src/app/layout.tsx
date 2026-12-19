import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Fair Claim — IRDAI Health Insurance Policy X-Ray & Claim Auditor",
  description:
    "Decode room-rent traps, audit TPA hospital-bill deductions deterministically against IRDAI June 2020 & May 29, 2024 rules, and generate EN/HI/MR GRO appeal letters.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900">{children}</body>
    </html>
  );
}
