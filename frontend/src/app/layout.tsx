import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/Navbar";
import { ListProvider } from "@/lib/listStore";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  weight: ["400", "500", "600", "700", "800"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  weight: ["500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Radar de Ofertas — Comparador de Tabloides e Histórico de Preços",
  description:
    "Compare ofertas de supermercados da cidade, acompanhe a evolução histórica de preços e descubra onde sua lista de compras sai mais barata.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" className={`${plusJakarta.variable} ${jetbrainsMono.variable}`}>
      <body>
        <ListProvider>
          <Navbar />
          <main className="main-content">{children}</main>
        </ListProvider>
      </body>
    </html>
  );
}
