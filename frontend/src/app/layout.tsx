import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Tableau AI Chat POC",
  description: "Tableau dashboard with AI-powered natural language interface",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="ko">
      <body className="antialiased">{children}</body>
    </html>
  );
}
