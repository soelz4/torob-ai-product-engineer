import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TorobJob | Find your next move",
  description: "One place to explore job opportunities across Iran.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fa" dir="rtl" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
