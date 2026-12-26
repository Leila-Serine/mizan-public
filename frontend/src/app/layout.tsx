import type { Metadata } from "next";
import { Fraunces, DM_Sans, IBM_Plex_Sans_Arabic } from "next/font/google";
import "katex/dist/katex.min.css";
import "./globals.css";

const fraunces = Fraunces({ variable: "--font-fraunces", subsets: ["latin", "latin-ext"], display: "swap" });
const dmSans = DM_Sans({ variable: "--font-dm-sans", subsets: ["latin", "latin-ext"], display: "swap" });
const arabic = IBM_Plex_Sans_Arabic({ variable: "--font-arabic", subsets: ["arabic"], weight: ["400", "500", "600", "700"], display: "swap" });

export const metadata: Metadata = {
  title: "Mizān — Assistant documentaire Zakat",
  description: "Explorez les ouvrages de référence sur la Zakat et retrouvez chaque passage cité.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="fr"><body className={`${fraunces.variable} ${dmSans.variable} ${arabic.variable} antialiased`}>{children}</body></html>;
}
