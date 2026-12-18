import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

// The fonts ship with the app (Latin, Latin Extended and the rupee sign), so a build never
// depends on reaching Google Fonts. Licences: fonts/OFL-*.txt.
const geist = localFont({ src: "./fonts/Geist-Variable.woff2", variable: "--font-geist", display: "swap", weight: "100 900" });
const geistMono = localFont({ src: "./fonts/GeistMono-Variable.woff2", variable: "--font-geist-mono", display: "swap", weight: "100 900" });
const crimson = localFont({ src: "./fonts/CrimsonPro-Variable.woff2", variable: "--font-crimson", display: "swap", weight: "200 900" });

export const metadata: Metadata = {
  title: "Swa.Neeti | Legal Case Workspace",
  description: "Structured legal case analysis with Indian statutes and Supreme Court precedent.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${geist.variable} ${geistMono.variable} ${crimson.variable}`}>
      <body className="min-h-screen bg-shell-bg text-text-primary font-sans antialiased selection:bg-accent-brass selection:text-shell-bg">
        {children}
      </body>
    </html>
  );
}
