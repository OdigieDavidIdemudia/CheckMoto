import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CheckMoto — Know before you buy",
  description: "Guided used-car inspection and price check for the Nigerian market.",
  manifest: "/manifest.webmanifest",
  applicationName: "CheckMoto",
  icons: {
    icon: [{ url: "/favicon.svg", type: "image/svg+xml" }],
    apple: [{ url: "/icon-192.png", sizes: "192x192", type: "image/png" }],
  },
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
        {/* Capture the install event before hydration so the prompt can reuse it later. */}
        <script
          dangerouslySetInnerHTML={{
            __html:
              'window.addEventListener("beforeinstallprompt",function(e){e.preventDefault();window.__checkmotoInstallPrompt=e;window.dispatchEvent(new Event("checkmoto:installable"))});',
          }}
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
