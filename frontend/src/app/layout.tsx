import type { Metadata } from "next";
import { Noto_Sans, Noto_Sans_Sinhala, Noto_Sans_Tamil } from "next/font/google";

import { DialogProvider } from "@/components/Dialog";
import { Footer, Header } from "@/components/Header";
import { LanguageProvider } from "@/components/LanguageProvider";
import "./globals.css";

// One font family that covers English, Sinhala and Tamil, so all three look consistent.
const noto = Noto_Sans({ variable: "--font-noto", subsets: ["latin"] });
const notoSinhala = Noto_Sans_Sinhala({ variable: "--font-noto-sinhala", subsets: ["sinhala"] });
const notoTamil = Noto_Sans_Tamil({ variable: "--font-noto-tamil", subsets: ["tamil"] });

export const metadata: Metadata = {
  title: "GovAssist",
  description: "Your guide to Sri Lankan government services, with official sources.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${noto.variable} ${notoSinhala.variable} ${notoTamil.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col font-sans">
        <LanguageProvider>
          <DialogProvider>
            <Header />
            <main
              id="main"
              tabIndex={-1}
              className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-4 py-6 focus:outline-none"
            >
              {children}
            </main>
            <Footer />
          </DialogProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
