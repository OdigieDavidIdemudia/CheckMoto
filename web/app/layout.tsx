import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CheckMoto — Know before you buy",
  description: "Guided used-car inspection and price check for the Nigerian market.",
  manifest: "/manifest.webmanifest",
  applicationName: "CheckMoto",
  // Kiro's car mark: the tab icon drops the car so it stays readable at 16px.
  icons: { icon: [{ url: "/favicon.svg", type: "image/svg+xml" }] },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#070B12",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://checkmoto-api.onrender.com" crossOrigin="anonymous" />
        <link rel="dns-prefetch" href="https://checkmoto-api.onrender.com" />
        <script
          dangerouslySetInnerHTML={{
            __html:
              'try{var t=localStorage.getItem("checkmoto.theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}',
          }}
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
